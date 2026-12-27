"""正式 Flask 后端 API、版本化缓存与计算治理测试（王泽宇主责）。"""
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import backend.app as backend_app_mod
from backend.app import create_app

ROOT = Path(__file__).resolve().parents[1]
VALID_PAYLOAD = {
    'scenario_id': 'weekday_clear_lunch_normal',
    'capacity': 16,
    'replications': 3,
    'seed': 42,
}


class BackendApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(timeout_sec=10.0, max_concurrency=2, cache_size=16)
        self.client = self.app.test_client()

    def test_health_and_system_status(self):
        r1 = self.client.get('/api/v1/health')
        self.assertEqual(r1.status_code, 200)
        h = r1.get_json()
        self.assertEqual(h['status'], 'ok')
        self.assertTrue(h['model_version'].startswith('locker-model-'))

        r2 = self.client.get('/api/v1/system-status')
        self.assertEqual(r2.status_code, 200)
        st = r2.get_json()
        self.assertEqual(st['scenario_count'], 16)
        self.assertEqual(len(st['team_board']), 5)
        self.assertTrue(st['optimization_feed']['is_placeholder'])

    def test_static_web_and_mobile_pages(self):
        for path, marker in [
            ('/', '校园外卖柜'),
            ('/mobile', '爆仓预警'),
            ('/app.js', '/api/simulate'),
            ('/style.css', '@media'),
            ('/mobile.js', '/api/v1/predictions'),
            ('/mobile.css', '.wx-shell'),
        ]:
            with self.subTest(path=path):
                resp = self.client.get(path)
                self.assertEqual(resp.status_code, 200)
                self.assertIn(marker, resp.get_data(as_text=True))

    def test_scenarios_and_predictions_cache_hit(self):
        r_sc = self.client.get('/api/v1/scenarios')
        self.assertEqual(r_sc.status_code, 200)
        self.assertEqual(len(r_sc.get_json()['scenarios']), 16)

        r1 = self.client.post('/api/v1/predictions', json=VALID_PAYLOAD)
        self.assertEqual(r1.status_code, 200)
        d1 = r1.get_json()
        self.assertEqual(d1['meta']['cache_status'], 'MISS')
        self.assertEqual(r1.headers.get('X-Cache-Status'), 'MISS')
        self.assertEqual(d1['source_kind'], 'synthetic')

        # 相同请求命中版本化缓存
        r2 = self.client.post('/api/v1/predictions', json=VALID_PAYLOAD)
        self.assertEqual(r2.status_code, 200)
        d2 = r2.get_json()
        self.assertEqual(d2['meta']['cache_status'], 'HIT')
        self.assertEqual(d1['metrics'], d2['metrics'])
        self.assertEqual(d1['lockers'], d2['lockers'])

    def test_cache_invalidates_when_parameter_file_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cfg = {
                'schema_version': '1.0',
                'source_kind': 'synthetic',
                'provenance': '缓存版本失效测试 v1',
                'horizon_min': 30,
                'lockers': [{'id': 'A', 'capacity': 1, 'pickup_servers': 1}],
                'arrival_profiles': [[{'id': 'o1', 'arrival_min': 0, 'locker_id': 'A'}]],
                'notice_delay_samples_min': [0],
                'walk_samples_min': [5],
                'pickup_service_samples_min': [1],
            }
            cfg_file = tmp_dir / 's1.json'
            reg_file = tmp_dir / 'registry.json'
            cfg_file.write_text(json.dumps(cfg, ensure_ascii=False), encoding='utf-8')
            reg_file.write_text(json.dumps({'test_s1': 's1.json'}), encoding='utf-8')

            app = create_app(registry_path=reg_file)
            client = app.test_client()
            payload = {'scenario_id': 'test_s1', 'capacity': 1, 'replications': 2, 'seed': 1}

            res1 = client.post('/api/v1/predictions', json=payload).get_json()
            res2 = client.post('/api/v1/predictions', json=payload).get_json()
            self.assertEqual(res1['meta']['cache_status'], 'MISS')
            self.assertEqual(res2['meta']['cache_status'], 'HIT')
            v1 = res1['meta']['param_version']

            # 修改参数文件内容，确保不会命中旧缓存
            time.sleep(0.02)
            cfg['walk_samples_min'] = [15]
            cfg['provenance'] = '缓存版本失效测试 v2'
            cfg_file.write_text(json.dumps(cfg, ensure_ascii=False), encoding='utf-8')

            res3 = client.post('/api/v1/predictions', json=payload).get_json()
            self.assertEqual(res3['meta']['cache_status'], 'MISS')
            self.assertNotEqual(res3['meta']['param_version'], v1)
            self.assertGreater(
                res3['metrics']['arrival_to_pickup_min']['mean'],
                res1['metrics']['arrival_to_pickup_min']['mean'],
            )

    def test_empty_day_preserves_null_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            cfg = {
                'schema_version': '1.0',
                'source_kind': 'synthetic',
                'provenance': '零订单空日测试',
                'horizon_min': 30,
                'lockers': [{'id': 'A', 'capacity': 4, 'pickup_servers': 1}],
                'arrival_profiles': [[]],
                'notice_delay_samples_min': [0],
                'walk_samples_min': [5],
                'pickup_service_samples_min': [1],
            }
            (tmp_dir / 'empty.json').write_text(json.dumps(cfg), encoding='utf-8')
            reg = tmp_dir / 'registry.json'
            reg.write_text(json.dumps({'empty_day': 'empty.json'}), encoding='utf-8')

            client = create_app(registry_path=reg).test_client()
            resp = client.post('/api/v1/predictions', json={'scenario_id': 'empty_day', 'replications': 2, 'seed': 0})
            self.assertEqual(resp.status_code, 200)
            body = resp.get_json()
            self.assertEqual(body['metrics']['deposit_wait_min']['count'], 0)
            self.assertIsNone(body['metrics']['deposit_wait_min']['mean'])
            self.assertIsNone(body['metrics']['deposit_wait_min']['p90'])

    def test_error_mapping_and_guards(self):
        # 422 未知场景（不静默降级）
        r_422 = self.client.post('/api/v1/predictions', json={**VALID_PAYLOAD, 'scenario_id': 'no_such_scenario'})
        self.assertEqual(r_422.status_code, 422)
        self.assertEqual(r_422.get_json()['code'], 'SCENARIO_NOT_AVAILABLE')

        # 400 非法参数
        for bad in [
            {**VALID_PAYLOAD, 'capacity': 0},
            {**VALID_PAYLOAD, 'capacity': True},
            {**VALID_PAYLOAD, 'replications': 101},
            {**VALID_PAYLOAD, 'seed': -1},
            [],
        ]:
            r_400 = self.client.post('/api/v1/predictions', json=bad)
            self.assertEqual(r_400.status_code, 400)
            self.assertEqual(r_400.get_json()['code'], 'INVALID_MODEL_INPUT')

        # 415 非 JSON
        r_415 = self.client.post('/api/v1/predictions', data='hello', content_type='text/plain')
        self.assertEqual(r_415.status_code, 415)

        # 413 超过 16KB
        r_413 = self.client.post('/api/v1/predictions', data='{' + ' ' * 17000 + '}', content_type='application/json')
        self.assertEqual(r_413.status_code, 413)

        # 403 非法跨域
        r_403 = self.client.post('/api/v1/predictions', json=VALID_PAYLOAD, headers={'Origin': 'https://evil.example'})
        self.assertEqual(r_403.status_code, 403)

        # 429 并发受限
        gate = self.app.extensions['locker_state']['gate']
        gate.acquire()
        gate.acquire()
        try:
            r_429 = self.client.post('/api/v1/predictions', json={**VALID_PAYLOAD, 'seed': 99})
            self.assertEqual(r_429.status_code, 429)
            self.assertEqual(r_429.get_json()['code'], 'SERVICE_BUSY')
        finally:
            gate.release()
            gate.release()

    def test_timeout_and_internal_error_masking(self):
        slow_app = create_app(timeout_sec=0.05)
        slow_client = slow_app.test_client()

        def slow_predict(*_args, **_kwargs):
            time.sleep(0.25)
            return {}

        app_mod = sys.modules['backend.app']
        with patch.object(app_mod, 'predict', side_effect=slow_predict):
            r_504 = slow_client.post('/api/v1/predictions', json=VALID_PAYLOAD)
            self.assertEqual(r_504.status_code, 504)
            self.assertEqual(r_504.get_json()['code'], 'COMPUTATION_TIMEOUT')

        def boom(*_args, **_kwargs):
            raise RuntimeError('secret_internal_path_C:\\private')

        with patch.object(app_mod, 'predict', side_effect=boom):
            r_500 = self.client.post('/api/v1/predictions', json={**VALID_PAYLOAD, 'seed': 77})
            self.assertEqual(r_500.status_code, 500)
            body = r_500.get_json()
            self.assertEqual(body['code'], 'INTERNAL_ERROR')
            self.assertNotIn('secret_internal_path', body['error'])

    def test_optimization_schemes_placeholder_and_override(self):
        r_def = self.client.get('/api/v1/optimization-schemes')
        self.assertEqual(r_def.status_code, 200)
        d_def = r_def.get_json()
        self.assertTrue(d_def['is_placeholder'])
        self.assertGreaterEqual(len(d_def['schemes']), 3)

        # 模拟陈子吉正式交付文件后自动切换
        with tempfile.TemporaryDirectory() as tmp:
            formal = Path(tmp) / 'schemes.json'
            sample = dict(d_def)
            sample['is_placeholder'] = False
            sample['delivery_status'] = 'formal'
            formal.write_text(json.dumps(sample, ensure_ascii=False), encoding='utf-8')
            client = create_app(opt_schemes_path=formal).test_client()
            d_formal = client.get('/api/v1/optimization-schemes').get_json()
            self.assertFalse(d_formal['is_placeholder'])
            self.assertEqual(d_formal['delivery_status'], 'formal')

    def test_operations_timeline_and_governance_sandbox(self):
        # 1) predictions 返回运营风险与 12 段分时段红黄绿时间轴
        r_pred = self.client.post('/api/v1/predictions', json={
            'scenario_id': 'weekday_rain_lunch_normal',
            'capacity': 16, 'replications': 4, 'seed': 42, 'patience_min': 3.0,
        })
        self.assertEqual(r_pred.status_code, 200)
        ops = r_pred.get_json()['operations']
        self.assertEqual(len(ops['timeline']), 12)
        self.assertIn(ops['verdict']['level'], ('good', 'warn', 'danger'))
        self.assertGreaterEqual(ops['overflow_rate'], 0.0)

        # 2) governance-sandbox 验证软催取、邻柜分流、4 场景体检与缓存命中
        sb_payload = {
            'scenario_id': 'weekday_rain_lunch_normal',
            'capacity': 16, 'replications': 4, 'seed': 42,
            'patience_min': 3.0, 'speedup_pct': 20, 'divert_pct': 20,
            'divert_mode': 'peak_only', 'aux_capacity': 12,
        }
        r1 = self.client.post('/api/v1/governance-sandbox', json=sb_payload)
        self.assertEqual(r1.status_code, 200)
        d1 = r1.get_json()
        self.assertEqual(d1['meta']['cache_status'], 'MISS')
        self.assertGreaterEqual(len(d1['soft_vs_hard']['soft_sweep']), 4)
        self.assertEqual(len(d1['stress_matrix']), 4)
        # 分流后主柜满柜风险不应高于分流前
        self.assertLessEqual(
            d1['diversion']['after']['primary']['full_time_fraction'],
            d1['diversion']['before']['full_time_fraction'] + 1e-6,
        )

        r2 = self.client.post('/api/v1/governance-sandbox', json=sb_payload)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.get_json()['meta']['cache_status'], 'HIT')

        # 非法参数拦截
        self.assertEqual(
            self.client.post('/api/v1/governance-sandbox', json={**sb_payload, 'divert_mode': 'invalid'}).status_code,
            400,
        )


if __name__ == '__main__':
    unittest.main()
