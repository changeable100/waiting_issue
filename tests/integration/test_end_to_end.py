"""端到端集成测试：验证 Flask 服务与 locker_model 复现一致性及微信小程序源码完整性。"""
import json
from pathlib import Path
import re
import unittest

from backend.app import create_app
from locker_model import predict
from locker_model.adapters import JsonParameterProvider

ROOT = Path(__file__).resolve().parents[2]


class EndToEndIntegrationTests(unittest.TestCase):
    def test_flask_prediction_matches_direct_locker_model(self):
        provider = JsonParameterProvider(ROOT / 'examples' / 'registry.json')
        cfg = provider.get_config('weekday_rain_dinner_exam')
        cfg['lockers'][0]['capacity'] = 20
        direct = predict(cfg, seed=123, replications=5)

        client = create_app().test_client()
        resp = client.post('/api/v1/predictions', json={
            'scenario_id': 'weekday_rain_dinner_exam',
            'capacity': 20,
            'replications': 5,
            'seed': 123,
        })
        self.assertEqual(resp.status_code, 200)
        api_res = resp.get_json()
        self.assertEqual(api_res['metrics'], direct['metrics'])
        self.assertEqual(api_res['lockers'], direct['lockers'])
        self.assertEqual(api_res['provenance'], direct['provenance'])
        self.assertEqual(api_res['warnings'], direct['warnings'])

    def test_miniprogram_structure_and_route_alignment(self):
        mp_dir = ROOT / 'miniprogram'
        self.assertTrue((mp_dir / 'project.config.json').exists())
        self.assertTrue((mp_dir / 'app.json').exists())
        self.assertTrue((mp_dir / 'app.js').exists())
        self.assertTrue((mp_dir / 'app.wxss').exists())

        app_cfg = json.loads((mp_dir / 'app.json').read_text(encoding='utf-8'))
        for page in app_cfg['pages']:
            for ext in ('.wxml', '.wxss', '.js', '.json'):
                self.assertTrue((mp_dir / f'{page}{ext}').exists(), f'缺少小程序文件：{page}{ext}')

        for tab in app_cfg['tabBar']['list']:
            self.assertTrue((mp_dir / tab['iconPath']).exists())
            self.assertTrue((mp_dir / tab['selectedIconPath']).exists())

        # 检查小程序 utils/api.js 引用的所有 /api/v1/* 路由均已在 Flask 中注册
        api_js = (mp_dir / 'utils' / 'api.js').read_text(encoding='utf-8')
        mp_routes = set(re.findall(r"'(/api/v1/[a-zA-Z0-9_-]+)'", api_js))
        self.assertGreaterEqual(len(mp_routes), 4)

        flask_app = create_app()
        registered = {rule.rule for rule in flask_app.url_map.iter_rules()}
        for route in mp_routes:
            self.assertIn(route, registered, f'小程序调用的路由 {route} 未在 Flask 注册')


if __name__ == '__main__':
    unittest.main()
