"""正式 Flask 后端服务（王泽宇主责：wzy/system-integration）。

严格遵守模块边界：
- 仅通过 locker_model 公开接口调用仿真，不重写或修改 locker_model 核心逻辑；
- 不在服务层自行拟合参数或生成优化结论；
- 负责输入校验、HTTP 错误映射、规模限额、超时保护、并发限流、版本化缓存与联调交付。
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
import logging
import os
from pathlib import Path
import sys
import threading
import time
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / '.deps'))

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from locker_model import predict, simulate
from backend.analytics import run_governance_sandbox, summarize_operations
from backend.cache import VersionedLRUCache
from backend.store import (
    OptimizationResultStore,
    VersionedParameterStore,
    compute_model_version,
)

LABELS = {
    'weekday': '工作日', 'weekend': '周末', 'clear': '晴天', 'rain': '雨天',
    'lunch': '午高峰', 'dinner': '晚高峰', 'normal': '普通周', 'exam': '考试周',
}

ROUTE_MAPPING = [
    {'legacy': 'GET /api/scenarios', 'v1': 'GET /api/v1/scenarios', 'purpose': '获取可用情境目录、来源类型与参数版本'},
    {'legacy': 'POST /api/simulate', 'v1': 'POST /api/v1/predictions', 'purpose': '正式预测接口（多轮统计分布 + 版本化缓存，不返回全量轨迹）'},
    {'legacy': 'POST /api/simulate', 'v1': 'POST /api/v1/simulate', 'purpose': '完整仿真接口（多轮预测 + 首轮轨迹 + 12段拥堵预警与放地上风险）'},
    {'legacy': '—（新增）', 'v1': 'POST /api/v1/governance-sandbox', 'purpose': '治堵决策沙盘（硬扩容 vs 软催取等效换算、邻柜分流、4情境抗压体检）'},
    {'legacy': '—（新增）', 'v1': 'GET /api/v1/optimization-schemes', 'purpose': '读取优化模块交付的候选方案 JSON（当前挂载联调占位样例）'},
    {'legacy': '—（新增）', 'v1': 'GET /api/v1/health & /system-status', 'purpose': '健康检查、缓存命中率、参数/模型版本及联调状态'},
]

TEAM_BOARD = [
    {'member': '王泽宇', 'branch': 'wzy/system-integration', 'module': '正式系统、前后端与集成交付',
     'state': '本分支已交付 Flask v1、缓存/超时治理、Web 端与微信小程序原型'},
    {'member': '邹佩希', 'branch': 'zpx/model-development', 'module': '仿真核心与模型机制',
     'state': 'SimPy 核心、接口协议与 24 项基线测试已就绪（本分支零改动复用）'},
    {'member': '钟靓童', 'branch': 'zlt/technical-plan', 'module': '技术路线、指标规范与研究协调',
     'state': '待团队评审统一 tw/T2 口径与采样规范'},
    {'member': '陆遥', 'branch': 'ly/data-calibration', 'module': '数据处理、参数标定与实证验证',
     'state': '待实测数据清洗与参数注册表交付（系统已预留热插拔目录与版本检测）'},
    {'member': '陈子吉', 'branch': 'czj/optimization', 'module': '排队模型分析与配置优化',
     'state': '待候选配置搜索输出（系统已定义 JSON 契约与页面展示接入位）'},
]


def _bounded_int(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f'{name} 需为 {low}—{high} 之间的整数')
    return value


def _scenario_label(scenario_id: str) -> str:
    return ' · '.join(LABELS.get(part, part) for part in scenario_id.split('_'))


def create_app(
    *,
    registry_path=None,
    opt_schemes_path=None,
    timeout_sec=15.0,
    max_concurrency=2,
    cache_size=128,
    max_replications=100,
    max_orders=10000,
):
    app = Flask(__name__, static_folder=None)
    app.config['JSON_AS_ASCII'] = False
    app.config['MAX_CONTENT_LENGTH'] = 16 * 1024

    reg_path = Path(registry_path or os.environ.get('LOCKER_REGISTRY_PATH') or (ROOT / 'examples' / 'registry.json'))
    opt_path = Path(opt_schemes_path or os.environ.get('LOCKER_OPT_SCHEMES_PATH') or (ROOT / 'results' / 'optimization' / 'schemes.json'))
    placeholder_path = ROOT / 'backend' / 'fixtures' / 'optimization_contract_sample.json'

    param_store = VersionedParameterStore(reg_path)
    opt_store = OptimizationResultStore(opt_path, placeholder_path)
    cache = VersionedLRUCache(maxsize=cache_size)
    gate = threading.BoundedSemaphore(max_concurrency)
    executor = ThreadPoolExecutor(max_workers=max_concurrency)
    model_version = compute_model_version(ROOT)
    started_at = time.time()

    app.extensions['locker_state'] = {
        'param_store': param_store,
        'opt_store': opt_store,
        'cache': cache,
        'gate': gate,
        'executor': executor,
        'model_version': model_version,
        'timeout_sec': timeout_sec,
    }

    @app.errorhandler(RequestEntityTooLarge)
    def handle_too_large(_err):
        return jsonify({'code': 'PAYLOAD_TOO_LARGE', 'error': '请求体超过 16 KB 上限'}), 413

    @app.after_request
    def add_headers(resp):
        resp.headers['Cache-Control'] = 'no-store'
        resp.headers['X-Content-Type-Options'] = 'nosniff'
        resp.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        )
        return resp

    def _check_origin():
        origin = request.headers.get('Origin')
        if not origin:
            return None
        host = request.host
        allowed = {f'http://{host}', f'https://{host}', 'http://127.0.0.1:8765', 'http://localhost:8765'}
        if origin not in allowed:
            return jsonify({'code': 'FORBIDDEN_ORIGIN', 'error': '请求来源不被允许'}), 403
        return None

    # -------------------- 静态前端路由（Web 端 + 移动端 1:1 预览） --------------------
    @app.get('/')
    def index():
        return send_from_directory(ROOT / 'web', 'index.html')

    @app.get('/mobile')
    def mobile_page():
        return send_from_directory(ROOT / 'web', 'mobile.html')

    @app.get('/app.js')
    def app_js():
        return send_from_directory(ROOT / 'web', 'app.js', mimetype='text/javascript; charset=utf-8')

    @app.get('/style.css')
    def style_css():
        return send_from_directory(ROOT / 'web', 'style.css', mimetype='text/css; charset=utf-8')

    @app.get('/mobile.js')
    def mobile_js():
        return send_from_directory(ROOT / 'web', 'mobile.js', mimetype='text/javascript; charset=utf-8')

    @app.get('/mobile.css')
    def mobile_css():
        return send_from_directory(ROOT / 'web', 'mobile.css', mimetype='text/css; charset=utf-8')

    # -------------------- 健康检查与系统状态 --------------------
    @app.get('/api/v1/health')
    def health():
        return jsonify({
            'status': 'ok',
            'service': 'campus-locker-backend',
            'api_version': 'v1',
            'model_version': model_version,
            'registry_version': param_store.registry_version,
            'uptime_sec': round(time.time() - started_at, 1),
        }), 200

    @app.get('/api/v1/system-status')
    def system_status():
        opt_data = opt_store.load()
        return jsonify({
            'api_version': 'v1',
            'model_version': model_version,
            'registry_version': param_store.registry_version,
            'registry_source': str(reg_path.relative_to(ROOT)) if reg_path.is_relative_to(ROOT) else reg_path.name,
            'scenario_count': len(param_store.list_scenario_ids()),
            'optimization_feed': {
                'is_placeholder': opt_data.get('is_placeholder', True),
                'delivery_status': opt_data.get('delivery_status', 'unknown'),
                'file_version': opt_data.get('file_version', ''),
            },
            'limits': {
                'max_payload_bytes': 16 * 1024,
                'max_capacity': 200,
                'max_replications': max_replications,
                'max_orders_per_config': max_orders,
                'timeout_sec': timeout_sec,
                'max_concurrency': max_concurrency,
            },
            'cache': cache.stats(),
            'route_mapping': ROUTE_MAPPING,
            'team_board': TEAM_BOARD,
        }), 200

    @app.get('/api/scenarios')
    @app.get('/api/v1/scenarios')
    def list_scenarios():
        items = []
        for sid in param_store.list_scenario_ids():
            cfg, pver = param_store.get_scenario(sid)
            items.append({
                'id': sid,
                'label': _scenario_label(sid),
                'source_kind': cfg['source_kind'],
                'default_capacity': cfg['lockers'][0]['capacity'],
                'horizon_min': cfg['horizon_min'],
                'param_version': pver,
            })
        return jsonify({
            'registry_version': param_store.registry_version,
            'scenarios': items,
        }), 200

    @app.get('/api/v1/optimization-schemes')
    def get_optimization_schemes():
        try:
            data = opt_store.load()
            return jsonify(data), 200
        except Exception:
            app.logger.exception('Failed to load optimization schemes')
            return jsonify({'code': 'INTERNAL_ERROR', 'error': '无法读取优化方案配置'}), 500

    # -------------------- 核心计算调度（含校验、限额、版本缓存与超时） --------------------
    def _parse_and_prepare(payload, *, require_capacity=False):
        if not isinstance(payload, dict):
            raise ValueError('请求体必须为 JSON 对象')
        scenario_id = payload.get('scenario_id')
        if not isinstance(scenario_id, str) or not scenario_id.strip():
            raise ValueError('缺少有效的 scenario_id')

        config, param_version = param_store.get_scenario(scenario_id)

        if len(config['lockers']) > 10 or sum(map(len, config['arrival_profiles'])) > max_orders:
            raise ValueError('当前场景参数超出服务安全计算规模上限')

        default_cap = config['lockers'][0]['capacity']
        raw_cap = payload.get('capacity', None if require_capacity else default_cap)
        capacity = _bounded_int(raw_cap, '柜位容量', 1, 200)
        replications = _bounded_int(payload.get('replications', 20), '重复次数', 1, max_replications)
        seed = _bounded_int(payload.get('seed', 42), '随机种子', 0, 2147483647)
        raw_patience = payload.get('patience_min', 3.0)
        if isinstance(raw_patience, bool) or not isinstance(raw_patience, (int, float)) or not (0.5 <= float(raw_patience) <= 30.0):
            raise ValueError('骑手耐心阈值 patience_min 需为 0.5—30 分钟的数值')
        patience_min = round(float(raw_patience), 2)

        for bank in config['lockers']:
            bank['capacity'] = capacity

        settings = {
            'scenario_id': scenario_id,
            'scenario_label': _scenario_label(scenario_id),
            'capacity': capacity,
            'replications': replications,
            'seed': seed,
            'patience_min': patience_min,
        }
        return config, settings, param_version

    def _execute_compute(endpoint_name: str, *, include_trace: bool, require_capacity: bool):
        origin_err = _check_origin()
        if origin_err is not None:
            return origin_err
        if not request.is_json:
            return jsonify({'code': 'UNSUPPORTED_MEDIA_TYPE', 'error': '请求必须使用 application/json'}), 415
        payload = request.get_json(silent=True)
        if payload is None:
            return jsonify({'code': 'INVALID_MODEL_INPUT', 'error': '请求 JSON 格式无效'}), 400

        t0 = time.perf_counter()
        try:
            config, settings, param_version = _parse_and_prepare(payload, require_capacity=require_capacity)
        except LookupError as exc:
            return jsonify({'code': 'SCENARIO_NOT_AVAILABLE', 'error': str(exc)}), 422
        except (ValueError, TypeError, KeyError) as exc:
            return jsonify({'code': 'INVALID_MODEL_INPUT', 'error': str(exc)}), 400
        except Exception:
            app.logger.exception('Unexpected error while loading scenario')
            return jsonify({'code': 'INTERNAL_ERROR', 'error': '参数读取失败，请检查服务端配置'}), 500

        cache_key = (
            endpoint_name,
            model_version,
            param_version,
            settings['scenario_id'],
            settings['capacity'],
            settings['replications'],
            settings['seed'],
            settings['patience_min'],
        )
        cached_val = cache.get(cache_key)
        if cached_val is not None:
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            cached_val['meta'] = {
                'route': endpoint_name,
                'model_version': model_version,
                'param_version': param_version,
                'cache_status': 'HIT',
                'elapsed_ms': elapsed_ms,
            }
            resp = jsonify(cached_val)
            resp.headers['X-Cache-Status'] = 'HIT'
            return resp, 200

        if not gate.acquire(blocking=False):
            return jsonify({'code': 'SERVICE_BUSY', 'error': '当前并发仿真请求已满，请稍后重试'}), 429

        def _compute():
            pred = predict(config, seed=settings['seed'], replications=settings['replications'])
            runs = [simulate(config, settings['seed'] + i) for i in range(settings['replications'])]
            ops = summarize_operations(runs, config, patience_min=settings['patience_min'])
            if include_trace:
                return {'settings': settings, 'prediction': pred, 'single_run': runs[0], 'operations': ops}
            return {'settings': settings, **pred, 'operations': ops}

        try:
            future = executor.submit(_compute)
            result = future.result(timeout=timeout_sec)
            cache.set(cache_key, result)
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            result['meta'] = {
                'route': endpoint_name,
                'model_version': model_version,
                'param_version': param_version,
                'cache_status': 'MISS',
                'elapsed_ms': elapsed_ms,
            }
            resp = jsonify(result)
            resp.headers['X-Cache-Status'] = 'MISS'
            return resp, 200
        except FutureTimeout:
            logging.warning('Simulation timed out after %ss for %s', timeout_sec, settings['scenario_id'])
            return jsonify({
                'code': 'COMPUTATION_TIMEOUT',
                'error': f'仿真计算超过 {timeout_sec:g} 秒上限，请减少重复次数后重试',
            }), 504
        except (ValueError, TypeError, KeyError) as exc:
            return jsonify({'code': 'INVALID_MODEL_INPUT', 'error': str(exc)}), 400
        except Exception:
            app.logger.exception('Model execution failed')
            return jsonify({'code': 'INTERNAL_ERROR', 'error': '仿真服务内部异常，请检查后端日志'}), 500
        finally:
            gate.release()

    @app.post('/api/v1/predictions')
    def api_v1_predictions():
        return _execute_compute('/api/v1/predictions', include_trace=False, require_capacity=False)

    @app.post('/api/v1/simulate')
    def api_v1_simulate():
        return _execute_compute('/api/v1/simulate', include_trace=True, require_capacity=False)

    @app.post('/api/simulate')
    def api_legacy_simulate():
        return _execute_compute('/api/simulate', include_trace=True, require_capacity=True)

    @app.post('/api/v1/governance-sandbox')
    def api_v1_governance_sandbox():
        origin_err = _check_origin()
        if origin_err is not None:
            return origin_err
        if not request.is_json:
            return jsonify({'code': 'UNSUPPORTED_MEDIA_TYPE', 'error': '请求必须使用 application/json'}), 415
        payload = request.get_json(silent=True)
        if payload is None:
            return jsonify({'code': 'INVALID_MODEL_INPUT', 'error': '请求 JSON 格式无效'}), 400

        t0 = time.perf_counter()
        try:
            config, settings, param_version = _parse_and_prepare(payload, require_capacity=False)
            speedup_pct = _bounded_int(payload.get('speedup_pct', 20), '催取提速比例', 0, 50)
            divert_pct = _bounded_int(payload.get('divert_pct', 20), '邻柜分流比例', 0, 50)
            aux_capacity = _bounded_int(payload.get('aux_capacity', 12), '隔壁副柜格口数', 4, 200)
            divert_mode = payload.get('divert_mode', 'peak_only')
            if divert_mode not in ('peak_only', 'all_window'):
                raise ValueError('divert_mode 仅支持 peak_only 或 all_window')
            sandbox_reps = min(settings['replications'], 20)
        except LookupError as exc:
            return jsonify({'code': 'SCENARIO_NOT_AVAILABLE', 'error': str(exc)}), 422
        except (ValueError, TypeError, KeyError) as exc:
            return jsonify({'code': 'INVALID_MODEL_INPUT', 'error': str(exc)}), 400

        cache_key = (
            '/api/v1/governance-sandbox',
            model_version,
            param_version,
            settings['scenario_id'],
            settings['capacity'],
            sandbox_reps,
            settings['seed'],
            settings['patience_min'],
            speedup_pct,
            divert_pct,
            divert_mode,
            aux_capacity,
        )
        cached_val = cache.get(cache_key)
        if cached_val is not None:
            cached_val['meta'] = {
                'route': '/api/v1/governance-sandbox',
                'model_version': model_version,
                'param_version': param_version,
                'cache_status': 'HIT',
                'elapsed_ms': round((time.perf_counter() - t0) * 1000.0, 2),
            }
            resp = jsonify(cached_val)
            resp.headers['X-Cache-Status'] = 'HIT'
            return resp, 200

        if not gate.acquire(blocking=False):
            return jsonify({'code': 'SERVICE_BUSY', 'error': '当前并发仿真请求已满，请稍后重试'}), 429

        try:
            future = executor.submit(
                run_governance_sandbox,
                config,
                capacity=settings['capacity'],
                replications=sandbox_reps,
                seed=settings['seed'],
                patience_min=settings['patience_min'],
                speedup_pct=speedup_pct,
                divert_pct=divert_pct,
                divert_mode=divert_mode,
                aux_capacity=aux_capacity,
                param_store=param_store,
            )
            result = future.result(timeout=timeout_sec)
            result['settings']['scenario_id'] = settings['scenario_id']
            result['settings']['scenario_label'] = settings['scenario_label']
            cache.set(cache_key, result)
            result['meta'] = {
                'route': '/api/v1/governance-sandbox',
                'model_version': model_version,
                'param_version': param_version,
                'cache_status': 'MISS',
                'elapsed_ms': round((time.perf_counter() - t0) * 1000.0, 2),
            }
            resp = jsonify(result)
            resp.headers['X-Cache-Status'] = 'MISS'
            return resp, 200
        except FutureTimeout:
            return jsonify({'code': 'COMPUTATION_TIMEOUT', 'error': f'沙盘推演超过 {timeout_sec:g} 秒上限，请重试'}), 504
        except Exception:
            app.logger.exception('Governance sandbox execution failed')
            return jsonify({'code': 'INTERNAL_ERROR', 'error': '治堵沙盘计算失败，请检查后端日志'}), 500
        finally:
            gate.release()

    return app


app = create_app()


def main():
    parser = argparse.ArgumentParser(description='校园外卖柜正式 Flask 后端服务')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true')
    args = parser.parse_args()
    url = f'http://{args.host}:{args.port}'
    print(f'Campus Locker Formal Backend (Flask v1): {url}', flush=True)
    print(f'Mobile MiniProgram Preview:              {url}/mobile', flush=True)
    if args.open:
        webbrowser.open(url)
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == '__main__':
    main()
