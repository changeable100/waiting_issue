"""面向现实运营与投递决策的后处理分析模块（王泽宇系统层扩展）。

严格遵守模块边界：
- 仅通过 locker_model.simulate 公开接口获取逐单记录与事件轨迹，零修改 locker_model 核心；
- 将原始排队仿真指标翻译为易懂的运营/投递风险指标：
  1. 溢流/放地上风险（等待超过骑手耐心阈值的订单占比与预计份数）；
  2. 12 段分时段红黄绿爆仓预警时间轴（10 分钟粒度）；
  3. 软治理（催取缩短占格）与硬扩容等效换算；
  4. 多柜邻柜分流推演（A 柜 → 邻近 B 柜）及 4 情境抗压体检。
"""
from copy import deepcopy
import math
import statistics

from locker_model import simulate


STRESS_SCENARIOS = [
    ('weekday_clear_lunch_normal', '平日晴天午峰', '日常基准负载'),
    ('weekday_rain_lunch_normal', '平日雨天午峰', '雨天点单暴增'),
    ('weekday_clear_dinner_exam', '考试周晴天晚峰', '考试周集中用餐'),
    ('weekday_rain_dinner_exam', '考试周雨天晚峰', '极端叠加高压'),
]


def _slice_full_fraction(trace, locker_id, capacity, t_start, t_end):
    """计算某柜体在 [t_start, t_end) 时间窗内的满柜时间占比（精确事件积分）。"""
    pts = [p for p in trace if p['locker_id'] == locker_id]
    if not pts or t_end <= t_start:
        return 0.0
    full_time = 0.0
    for i, pt in enumerate(pts):
        seg_start = pt['time_min']
        seg_end = pts[i + 1]['time_min'] if i + 1 < len(pts) else max(t_end, seg_start)
        overlap_start = max(seg_start, t_start)
        overlap_end = min(seg_end, t_end)
        if overlap_end > overlap_start and pt['occupied'] >= capacity:
            full_time += overlap_end - overlap_start
    return full_time / (t_end - t_start)


def _verdict_from_metrics(full_frac, dep_wait, overflow_rate, patience_min):
    if full_frac < 0.20 and dep_wait < 1.0 and overflow_rate < 0.08:
        return {
            'level': 'good',
            'badge': '顺畅',
            'headline': '当前比较顺畅，骑手基本随到随存，不易堆地上',
            'advice': '无需额外干预，保持常规投递与取餐节奏即可。',
        }
    if full_frac < 0.50 and dep_wait < 3.5 and overflow_rate < 0.25:
        return {
            'level': 'warn',
            'badge': '偏挤',
            'headline': '高峰中段有些拥挤，部分时段骑手需要等空位',
            'advice': f'约 {overflow_rate * 100:.0f}% 外卖等待超过 {patience_min:g} 分钟，建议在黄色/红色时段提醒学生尽快取餐或适当分流。',
        }
    return {
        'level': 'danger',
        'badge': '易爆仓',
        'headline': f'很容易塞满爆仓！约 {overflow_rate * 100:.0f}% 外卖可能存不进去、被迫放地上',
        'advice': '建议立即结合「邻柜分流 + 弹窗催取提速」缓解主柜压力，或评估扩容格口。',
    }


def summarize_operations(runs, config, *, patience_min=3.0, bin_size_min=10):
    """将多轮 simulate() 结果汇总为运营与投递决策视图（含溢流风险与分时段红黄绿预警）。"""
    horizon = float(config['horizon_min'])
    n_bins = max(1, int(math.ceil(horizon / bin_size_min)))
    lockers = config['lockers']
    primary = lockers[0]
    n_runs = max(1, len(runs))

    all_orders = [o for r in runs for o in r['orders']]
    total_orders = len(all_orders)
    overflow_cnt = sum(1 for o in all_orders if o['deposit_wait_min'] > patience_min)
    overflow_rate = (overflow_cnt / total_orders) if total_orders else 0.0
    overflow_per_peak = overflow_cnt / n_runs
    avg_orders_per_peak = total_orders / n_runs

    dep_mean = statistics.mean(o['deposit_wait_min'] for o in all_orders) if all_orders else 0.0
    stu_mean = statistics.mean(o['student_queue_wait_min'] for o in all_orders) if all_orders else 0.0
    full_frac = statistics.mean(r['lockers'][0]['full_time_fraction'] for r in runs) if runs else 0.0
    util_frac = statistics.mean(r['lockers'][0]['utilization'] for r in runs) if runs else 0.0

    # 分时段 10 分钟切片预警
    timeline = []
    for k in range(n_bins):
        t0 = k * bin_size_min
        t1 = min(horizon, (k + 1) * bin_size_min)
        slice_orders = [o for o in all_orders if t0 <= o['arrival_min'] < t1]
        s_wait = statistics.mean(o['deposit_wait_min'] for o in slice_orders) if slice_orders else 0.0
        s_over = (sum(1 for o in slice_orders if o['deposit_wait_min'] > patience_min) / len(slice_orders)) if slice_orders else 0.0
        s_full = statistics.mean(
            _slice_full_fraction(r['trace'], primary['id'], primary['capacity'], t0, t1)
            for r in runs
        ) if runs else 0.0

        if s_full >= 0.55 or s_wait >= 3.0 or s_over >= 0.30:
            level, text = 'danger', '爆仓风险'
        elif s_full >= 0.25 or s_wait >= 1.0 or s_over >= 0.10:
            level, text = 'warn', '偏挤预警'
        else:
            level, text = 'good', '顺畅'

        timeline.append({
            'index': k,
            'start_min': int(t0),
            'end_min': int(t1),
            'label': f'{int(t0)}–{int(t1)}分',
            'full_prob': round(s_full, 4),
            'deposit_wait_mean_min': round(s_wait, 2),
            'overflow_rate': round(s_over, 4),
            'arrival_count_mean': round(len(slice_orders) / n_runs, 1),
            'level': level,
            'status_text': text,
        })

    busy_bins = [b for b in timeline if b['level'] in ('danger', 'warn')]
    danger_bins = [b for b in timeline if b['level'] == 'danger']
    if danger_bins:
        peak_summary = f'第 {danger_bins[0]["start_min"]}–{danger_bins[-1]["end_min"]} 分钟最容易爆仓（高危时段共 {len(danger_bins) * bin_size_min} 分钟），建议此时开启分流或催取。'
    elif busy_bins:
        peak_summary = f'第 {busy_bins[0]["start_min"]}–{busy_bins[-1]["end_min"]} 分钟相对偏挤，其余时段基本顺畅。'
    else:
        peak_summary = '全时段整体顺畅，未出现明显连续满柜爆仓时段。'

    return {
        'patience_min': patience_min,
        'avg_orders_per_peak': round(avg_orders_per_peak, 1),
        'overflow_rate': round(overflow_rate, 4),
        'overflow_orders_mean': round(overflow_per_peak, 1),
        'full_time_fraction': round(full_frac, 4),
        'utilization': round(util_frac, 4),
        'deposit_wait_mean_min': round(dep_mean, 2),
        'student_queue_wait_mean_min': round(stu_mean, 2),
        'verdict': _verdict_from_metrics(full_frac, dep_mean, overflow_rate, patience_min),
        'peak_window_summary': peak_summary,
        'timeline': timeline,
    }


def _run_many(config, seed, replications):
    return [simulate(config, seed + i) for i in range(replications)]


def _apply_speedup(config, speedup_pct):
    variant = deepcopy(config)
    factor = max(0.3, 1.0 - speedup_pct / 100.0)
    variant['walk_samples_min'] = [round(max(0.5, v * factor), 3) for v in variant['walk_samples_min']]
    return variant


def _build_diverted_config(config, aux_capacity, divert_pct, divert_mode, busy_windows):
    """基于 locker_model 原生多柜支持构造「主柜 A + 隔壁副柜 B」分流配置。"""
    variant = deepcopy(config)
    primary = variant['lockers'][0]
    aux_id = 'B' if primary['id'] != 'B' else 'B2'
    variant['lockers'] = [
        deepcopy(primary),
        {'id': aux_id, 'capacity': aux_capacity, 'pickup_servers': primary['pickup_servers']},
    ]
    if divert_pct <= 0:
        return variant, primary['id'], aux_id

    # 确定性按比例将符合条件的订单分流至隔壁 B 柜（保证公共随机数与可复现）
    for profile in variant['arrival_profiles']:
        eligible_idx = []
        for idx, order in enumerate(profile):
            if divert_mode == 'peak_only' and busy_windows:
                in_peak = any(t0 <= order['arrival_min'] < t1 for t0, t1 in busy_windows)
                if not in_peak:
                    continue
            eligible_idx.append(idx)

        acc = 0.0
        step = divert_pct / 100.0
        for idx in eligible_idx:
            acc += step
            if acc >= 1.0 - 1e-9:
                profile[idx]['locker_id'] = aux_id
                acc -= 1.0
    return variant, primary['id'], aux_id


def _summarize_multi_bank(runs, primary_id, aux_id, patience_min):
    n_runs = max(1, len(runs))
    all_orders = [o for r in runs for o in r['orders']]
    p_orders = [o for o in all_orders if o['locker_id'] == primary_id]
    a_orders = [o for o in all_orders if o['locker_id'] == aux_id]

    def bank_stats(orders, bid):
        full_vals = []
        util_vals = []
        for r in runs:
            for b in r['lockers']:
                if b['locker_id'] == bid:
                    full_vals.append(b['full_time_fraction'])
                    util_vals.append(b['utilization'])
        over_cnt = sum(1 for o in orders if o['deposit_wait_min'] > patience_min)
        return {
            'locker_id': bid,
            'orders_mean': round(len(orders) / n_runs, 1),
            'deposit_wait_mean_min': round(statistics.mean(o['deposit_wait_min'] for o in orders), 2) if orders else 0.0,
            'overflow_rate': round(over_cnt / len(orders), 4) if orders else 0.0,
            'overflow_orders_mean': round(over_cnt / n_runs, 1),
            'full_time_fraction': round(statistics.mean(full_vals), 4) if full_vals else 0.0,
            'utilization': round(statistics.mean(util_vals), 4) if util_vals else 0.0,
        }

    total_over = sum(1 for o in all_orders if o['deposit_wait_min'] > patience_min)
    return {
        'primary': bank_stats(p_orders, primary_id),
        'auxiliary': bank_stats(a_orders, aux_id),
        'overall_deposit_wait_mean_min': round(statistics.mean(o['deposit_wait_min'] for o in all_orders), 2) if all_orders else 0.0,
        'overall_overflow_rate': round(total_over / len(all_orders), 4) if all_orders else 0.0,
        'overall_overflow_orders_mean': round(total_over / n_runs, 1),
    }


def run_governance_sandbox(
    config,
    *,
    capacity,
    replications=12,
    seed=42,
    patience_min=3.0,
    speedup_pct=20,
    divert_pct=20,
    divert_mode='peak_only',
    aux_capacity=12,
    param_store=None,
):
    """运行三大现实治堵杠杆沙盘：
    1) 软治理（催取加快学生取餐）vs 硬扩容（增加实体格口）等效换算；
    2) 多柜分流（将主柜部分高峰订单分流至隔壁 B 柜）；
    3) 4 类典型校园高压情境抗压体检（现状 vs 组合策略）。
    """
    base_cfg = deepcopy(config)
    for b in base_cfg['lockers']:
        b['capacity'] = capacity

    base_runs = _run_many(base_cfg, seed, replications)
    base_ops = summarize_operations(base_runs, base_cfg, patience_min=patience_min)

    # 1. 软治理扫描：催取缩短占格时长 0% / 10% / 20% / 30%（及用户选定档位）
    speed_levels = sorted(set([0, 10, 20, 30, speedup_pct]))
    soft_sweep = []
    selected_soft = None
    for pct in speed_levels:
        if pct == 0:
            ops = base_ops
        else:
            s_cfg = _apply_speedup(base_cfg, pct)
            ops = summarize_operations(_run_many(s_cfg, seed, replications), s_cfg, patience_min=patience_min)
        row = {
            'speedup_pct': pct,
            'label': '现状不催取' if pct == 0 else f'取餐加快 {pct}%',
            'full_time_fraction': ops['full_time_fraction'],
            'deposit_wait_mean_min': ops['deposit_wait_mean_min'],
            'overflow_rate': ops['overflow_rate'],
            'overflow_orders_mean': ops['overflow_orders_mean'],
            'utilization': ops['utilization'],
        }
        soft_sweep.append(row)
        if pct == speedup_pct:
            selected_soft = row

    # 2. 硬扩容扫描：增加实体格口 +0 / +2 / +4 / +6 / +8 / +12，计算等效免费格口数
    deltas = [0, 2, 4, 6, 8, 12]
    hard_sweep = []
    for d in deltas:
        c = capacity + d
        if d == 0:
            ops = base_ops
        else:
            h_cfg = deepcopy(base_cfg)
            for b in h_cfg['lockers']:
                b['capacity'] = c
            ops = summarize_operations(_run_many(h_cfg, seed, replications), h_cfg, patience_min=patience_min)
        hard_sweep.append({
            'extra_slots': d,
            'capacity': c,
            'label': f'{c} 格（现状）' if d == 0 else f'{c} 格（+{d} 格）',
            'full_time_fraction': ops['full_time_fraction'],
            'deposit_wait_mean_min': ops['deposit_wait_mean_min'],
            'overflow_rate': ops['overflow_rate'],
            'overflow_orders_mean': ops['overflow_orders_mean'],
            'utilization': ops['utilization'],
        })

    # 计算软催取等效于增加多少个实体格口（按满柜占比与投递等待综合逼近）
    equiv_slots = 0
    if speedup_pct > 0 and selected_soft is not None:
        target_full = selected_soft['full_time_fraction']
        target_wait = selected_soft['deposit_wait_mean_min']
        best = None
        for h in hard_sweep:
            if h['extra_slots'] > 0 and h['full_time_fraction'] <= target_full + 0.02 and h['deposit_wait_mean_min'] <= target_wait + 0.15:
                best = h['extra_slots']
                break
        if best is None:
            # 找最接近的扩容档位
            best = min(
                hard_sweep[1:],
                key=lambda h: abs(h['full_time_fraction'] - target_full) + 0.05 * abs(h['deposit_wait_mean_min'] - target_wait),
            )['extra_slots']
        equiv_slots = best

    if speedup_pct == 0:
        soft_headline = '当前未开启催取加速（拖动滑块看看“不买新柜子”能省多少硬件）'
    elif base_ops['full_time_fraction'] < 0.05 and base_ops['deposit_wait_mean_min'] < 0.2:
        soft_headline = f'当前场景本身已很宽松；若换到雨天/考试周高压场景，取餐加快 {speedup_pct}% 的减堵效果会非常明显'
    else:
        full_drop = max(0.0, (base_ops['full_time_fraction'] - selected_soft['full_time_fraction']) * 100.0)
        soft_headline = f'让学生取餐加快 {speedup_pct}%，满柜风险直降 {full_drop:.1f} 个百分点，效果相当于免费多建约 +{equiv_slots} 个实体格口'

    # 3. 邻柜分流推演（A 柜 → 隔壁 B 柜）
    busy_windows = [(b['start_min'], b['end_min']) for b in base_ops['timeline'] if b['level'] in ('danger', 'warn')]
    div_cfg, pid, aid = _build_diverted_config(base_cfg, aux_capacity, divert_pct, divert_mode, busy_windows)
    div_runs = _run_many(div_cfg, seed, replications)
    div_summary = _summarize_multi_bank(div_runs, pid, aid, patience_min)

    saved_floor_orders = max(0.0, base_ops['overflow_orders_mean'] - div_summary['overall_overflow_orders_mean'])
    full_drop_div = max(0.0, (base_ops['full_time_fraction'] - div_summary['primary']['full_time_fraction']) * 100.0)
    mode_label = '仅在偏挤/爆仓时段分流' if divert_mode == 'peak_only' else '全时段按比例分流'
    if divert_pct == 0:
        div_headline = '当前未启用邻柜分流（拖动分流滑块查看把部分外卖导去隔壁 B 柜的效果）'
    else:
        div_headline = f'把 {divert_pct}% 外卖分流到隔壁 B 柜（{aux_capacity} 格），主柜塞满风险降 {full_drop_div:.1f} 个百分点，每次高峰少堆地上约 {saved_floor_orders:.1f} 份'

    # 4. 4 类典型校园压力场景抗压体检表（现状 vs 「催取 + 邻柜分流」组合治理）
    stress_rows = []
    if param_store is not None:
        avail = set(param_store.list_scenario_ids())
        for sid, title, desc in STRESS_SCENARIOS:
            if sid not in avail:
                continue
            sc_cfg, _ = param_store.get_scenario(sid)
            for b in sc_cfg['lockers']:
                b['capacity'] = capacity
            sc_base_runs = _run_many(sc_cfg, seed, min(replications, 8))
            sc_base = summarize_operations(sc_base_runs, sc_cfg, patience_min=patience_min)

            # 组合策略：催取 speedup_pct% + 邻柜分流 divert_pct%
            combo_cfg = _apply_speedup(sc_cfg, speedup_pct)
            sc_busy = [(b['start_min'], b['end_min']) for b in sc_base['timeline'] if b['level'] in ('danger', 'warn')]
            combo_div_cfg, c_pid, c_aid = _build_diverted_config(combo_cfg, aux_capacity, divert_pct, divert_mode, sc_busy)
            combo_runs = _run_many(combo_div_cfg, seed, min(replications, 8))
            combo_stats = _summarize_multi_bank(combo_runs, c_pid, c_aid, patience_min)
            combo_verdict = _verdict_from_metrics(
                combo_stats['primary']['full_time_fraction'],
                combo_stats['overall_deposit_wait_mean_min'],
                combo_stats['overall_overflow_rate'],
                patience_min,
            )
            stress_rows.append({
                'scenario_id': sid,
                'title': title,
                'desc': desc,
                'before': {
                    'level': sc_base['verdict']['level'],
                    'badge': sc_base['verdict']['badge'],
                    'full_time_fraction': sc_base['full_time_fraction'],
                    'deposit_wait_mean_min': sc_base['deposit_wait_mean_min'],
                    'overflow_rate': sc_base['overflow_rate'],
                    'overflow_orders_mean': sc_base['overflow_orders_mean'],
                },
                'after': {
                    'level': combo_verdict['level'],
                    'badge': combo_verdict['badge'],
                    'full_time_fraction': combo_stats['primary']['full_time_fraction'],
                    'deposit_wait_mean_min': combo_stats['overall_deposit_wait_mean_min'],
                    'overflow_rate': combo_stats['overall_overflow_rate'],
                    'overflow_orders_mean': combo_stats['overall_overflow_orders_mean'],
                },
            })

    return {
        'schema_version': '1.0',
        'source_kind': config['source_kind'],
        'provenance': config['provenance'],
        'settings': {
            'capacity': capacity,
            'replications': replications,
            'seed': seed,
            'patience_min': patience_min,
            'speedup_pct': speedup_pct,
            'divert_pct': divert_pct,
            'divert_mode': divert_mode,
            'divert_mode_label': mode_label,
            'aux_capacity': aux_capacity,
        },
        'baseline': base_ops,
        'soft_vs_hard': {
            'headline': soft_headline,
            'equivalent_extra_slots': equiv_slots,
            'selected_soft': selected_soft,
            'soft_sweep': soft_sweep,
            'hard_sweep': hard_sweep,
        },
        'diversion': {
            'headline': div_headline,
            'saved_floor_orders': round(saved_floor_orders, 1),
            'full_drop_pct_points': round(full_drop_div, 1),
            'before': {
                'full_time_fraction': base_ops['full_time_fraction'],
                'deposit_wait_mean_min': base_ops['deposit_wait_mean_min'],
                'overflow_rate': base_ops['overflow_rate'],
                'overflow_orders_mean': base_ops['overflow_orders_mean'],
                'utilization': base_ops['utilization'],
            },
            'after': div_summary,
        },
        'stress_matrix': stress_rows,
        'warnings': [
            '当前沙盘推演基于合成负载验证“硬扩容 / 软催取 / 邻柜分流”机制，未改写 locker_model 核心；真实部署建议待实测参数标定后输出。',
        ],
    }
