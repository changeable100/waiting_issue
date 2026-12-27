# 系统设计与集成阶段进展报告

汇报人：王泽宇　汇报日期：2026年12月26日  
开发分支：`wzy/system-integration`（基于 `zpx/model-development` 切出）

## 已完成内容

依据《校园外卖柜项目五人详细分工方案》中“正式系统、前后端与集成交付”的主责边界，本阶段在不修改 `locker_model/` 核心代码的前提下完成以下工程交付：

1. **正式 Flask 后端服务（`backend/`）**：
   * 实现 `GET /api/v1/health`、`GET /api/v1/scenarios`、`POST /api/v1/predictions`、`POST /api/v1/simulate`、`POST /api/v1/governance-sandbox`、`GET /api/v1/optimization-schemes` 与 `GET /api/v1/system-status`，同时保留 `GET /api/scenarios` 与 `POST /api/simulate` 兼容。
   * 在不修改 `locker_model/` 核心的前提下新增后处理分析层（`backend/analytics.py`），输出「外卖放地上溢流风险」「12 段分时段爆仓红绿灯」「软催取 vs 硬扩容等效换算」「多柜邻柜分流」与「4 情境抗压体检」。
   * 实现计算治理：请求体大小限制（16 KB）、重复次数与订单规模限制、并发信号量限流（`429`）、单次执行超时保护（`504`）、规范 HTTP 错误映射（`400`/`403`/`413`/`415`/`422`/`429`/`500`/`504`），未知场景严格返回 `422 SCENARIO_NOT_AVAILABLE` 不静默降级。
   * 实现版本化 LRU 缓存（`backend/cache.py`、`backend/store.py`）：缓存键绑定模型代码版本摘要与参数文件 SHA-256 摘要，参数文件变更时自动失效，避免混用过期参数。
2. **正式 Web 交互界面升级与 1:1 手机预览（`web/`）**：
   * 保留原有 `web_server.py` 与 `Start_Demo.cmd` 可运行性，新增具备**自动创建虚拟环境与安装依赖能力**的一键启动脚本 `Start_System.cmd`，方便其他成员克隆后免配置直接体验。
   * 界面全面采用「大字易读人话 + 小字括号专业术语」设计，补齐参数变更未重跑提示、加载禁用态、错误提示、零订单 `null` 显式展示“无可用样本”、缓存 HIT/MISS 与耗时显示、基于模型 `trace` 的格口状态回放与双曲线展示、JSON 导出。
   * 新增 `/mobile` 移动端 1:1 预览页，未安装微信开发者工具的成员亦可直接在浏览器体验小程序全流程。
3. **原生微信小程序前端（`miniprogram/`）**：
   * 完成标准小程序项目结构（`project.config.json`、`app.json`、`utils/api.js`、3 个核心页面「爆仓预警 / 治堵沙盘 / 服务状态」及 6 枚 tabBar 图标），预置 `urlCheck: false` 与测试号配置，可直接导入微信开发者工具联调本机 Flask 后端，且支持页面内动态切换后端局域网 IP。
4. **上下游联调契约与系统文档（`docs/system/`）**：
   * 更新根目录 `README.md` 30 秒上手指南，输出 `API_CONTRACT.md`、`OPTIMIZATION_INPUT_CONTRACT.md` 与 `MINIPROGRAM_GUIDE.md`。
   * 预留参数目录热插拔环境变量 `LOCKER_REGISTRY_PATH`（对接陆遥参数输出）与优化方案输出路径 `results/optimization/schemes.json`（对接陈子吉优化输出），未交付前仅挂载明确标注的联调占位样例。

## 验证依据

* 执行 `python run.py test`：**35 / 35 项测试全部通过**（涵盖原有 16 项 `locker_model` 测试、8 项 `web_server.py` 测试，以及新增的 11 项 `tests/test_backend_api.py` 与 `tests/integration/test_end_to_end.py`，覆盖正式路由、版本化缓存命中与参数变更失效、空日 `null` 保持、分时段预警与治堵沙盘、错误码与超时保护、前后端端到端复现及小程序目录结构一致性检查）。
* `git diff zpx/model-development -- locker_model/` 为空，确认未越权改动模型核心。

## 局限与待联调事项

* 当前挂载的全部 16 类场景仍为合成数据（`synthetic`），优化方案页当前展示的是接口联调占位样例，不能据此宣称等待预测精度或 10% 改善目标已达成。
* 尚未进行公网 HTTPS 部署与微信正式 AppID 线上发布，当前面向本地局域网演示与微信开发者工具测试号联调。
* 下一步待陆遥交付实测标定参数注册表、陈子吉交付正式优化方案 JSON、钟靓童组织确认研究口径后，在 `integration/model` 分支完成跨模块正式联调。
