"""合成场景是工程测试夹具，系数不代表校园测量值。"""
import csv
import json
from copy import deepcopy
from pathlib import Path
from locker_model import compare_capacities, predict, simulate

ROOT = Path(__file__).resolve().parent


def run_pickup_sensitivity(config, *, seed, replications):
    """逐项改变取餐条件，实验假设与原配置来源一并保留。"""
    fast_pickup = deepcopy(config)
    fast_pickup['pickup_service_samples_min'] = [5 / 60, 10 / 60, 15 / 60]

    single_server = deepcopy(config)
    for bank in single_server['lockers']:
        bank['pickup_servers'] = 1

    initial_backlog = deepcopy(config)
    for bank in initial_backlog['lockers']:
        bank.setdefault('initial_pickup_arrivals_min', [15] * (bank['capacity'] // 2))

    scenarios = [
        ('baseline', config, '原配置'),
        ('fast_pickup', fast_pickup, '操作取 5、10、15 秒的试验值。资料包 L01/S01 仅记载数秒。'),
        ('single_pickup_server', single_server, '每柜只允许一人操作，测试取餐通道受限。'),
        ('initial_backlog', initial_backlog, '无明确初始状态的柜体假定半满（向下取整），已有订单的学生在第 15 分钟同时到柜。'),
    ]
    results = {}
    for name, variant, assumption in scenarios:
        if name != 'baseline':
            variant['source_kind'] = 'synthetic' if config['source_kind'] == 'synthetic' else 'mixed'
            variant['provenance'] += f'；敏感性试验假设（非实测）：{assumption}'
        results[name] = predict(variant, seed=seed, replications=replications)
    return results


def run():
    registry = json.loads((ROOT / 'examples' / 'registry.json').read_text(encoding='utf-8'))
    rows = []
    full = []
    for scenario, relative in registry.items():
        config = json.loads((ROOT / 'examples' / relative).read_text(encoding='utf-8'))
        results = compare_capacities(config, [8, 16, 24], seed=42, replications=20)
        full.append({'scenario_id': scenario, 'results': results})
        for item in results:
            p = item['prediction']
            rows.append({'scenario_id': scenario, 'source_kind': 'synthetic',
                         'capacity_per_locker': item['capacity_per_locker'],
                         'deposit_wait_mean_min': p['metrics']['deposit_wait_min']['mean'],
                         'student_queue_wait_mean_min': p['metrics']['student_queue_wait_min']['mean'],
                         'total_queue_wait_p90_min': p['metrics']['total_queue_wait_min']['p90'],
                         'utilization': p['lockers'][0]['utilization'],
                         'full_time_fraction': p['lockers'][0]['full_time_fraction']})
    out = ROOT / 'results'
    out.mkdir(exist_ok=True)
    (out / 'experiments.json').write_text(json.dumps(full, ensure_ascii=False, indent=2), encoding='utf-8')
    with (out / 'experiments.csv').open('w', newline='', encoding='utf-8-sig') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    baseline = json.loads((ROOT / 'examples' / 'synthetic_config.json').read_text(encoding='utf-8'))
    (out / 'single_run.json').write_text(json.dumps(simulate(baseline, seed=42), ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{len(rows)} scenario/capacity combinations, 20 replications each -> {out}')


if __name__ == '__main__':
    run()
