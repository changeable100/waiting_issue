# 校园外卖柜优化建模与仿真

本项目面向校园外卖集中到达、柜位紧张和取餐时间难以预估的问题，采用数据处理、离散事件仿真、配置优化与交互展示相结合的方式，研究等待时间分布及柜体资源配置。研究场景来自立项申请书，当前软件原型使用合成测试数据，尚未形成真实校园预测精度或实际配置收益结论。

## 分支与职责入口

| 分支 | 主责模块 | 内容说明 |
| --- | --- | --- |
| `main` | 团队公共 | 项目公共介绍、总体架构、成员职责、数据与指标约定及匿名观测模板 |
| `zlt/technical-plan` | 钟靓童（技术路线与统一规范） | 细化技术路线、五人分工与交接矩阵、统一指标字典、实地与问卷采集规范、文献参数记录及待评审技术决定清单 |
| [`zpx/model-development`](https://github.com/changeable100/waiting_issue/tree/zpx/model-development) | 邹佩希（仿真核心与模型机制） | SimPy 仿真引擎、本地网页原型、单元测试、合成场景配置、阶段报告与接口契约 |

`main` 与 `zlt/technical-plan` 为公共方案与技术规范入口，不包含完整应用代码。如需在本机运行仿真模型与本地演示网页，请检出 `zpx/model-development` 分支并参考其启动说明：

```powershell
git clone --branch zpx/model-development https://github.com/changeable100/waiting_issue.git
cd waiting_issue
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe web_server.py --open
```

## 项目协作主线

统一规范与口径（钟靓童） → 数据清洗、参数标定与留出验证（陆遥） → SimPy 离散事件仿真（邹佩希） → 候选配置优化与敏感性分析（陈子吉） → 正式服务、网页与小程序集成展示（王泽宇）。

模型以经验到达轨迹和通知、步行、取餐操作样本池作为输入，分别输出骑手投递等待（`deposit_wait_min`）、学生取餐操作排队（`student_queue_wait_min`）、双端总排队（`total_queue_wait_min`）、到柜至取走总延迟（`arrival_to_pickup_min`）以及窗口时间加权利用率（`utilization`）和满柜时长占比（`full_time_fraction`）。跨模块待确认口径见技术决定记录。

## 规范与研究文档索引

### 公共总体规范（`docs/project/`）
- [项目目标与技术路线计划](docs/project/PROJECT_PLAN.md)
- [总体架构与模块接口规范](docs/project/ARCHITECTURE.md)
- [团队五人分工与 Git 协作规范](docs/project/COLLABORATION.md)
- [数据规范与统一指标字典](docs/project/DATA_AND_METRICS.md)

### 采集规范与理论依据（`docs/research/`）
- [实地观测与问卷数据采集规范](docs/research/COLLECTION_SPEC.md)
- [理论依据、文献参数与假设边界记录](docs/research/LITERATURE_AND_THEORY.md)
- [匿名观测字段模板](data/templates/observations_template.csv)

### 技术决定与阶段报告（`docs/decisions/`、`reports/`）
- [技术决定与待评审问题记录（DR-01 ~ DR-06）](docs/decisions/DECISION_LOG.md)
- [钟靓童阶段报告：技术路线、统一指标规范与采集方案梳理](reports/zlt_01_technical_plan_and_specs.md)

本仓库不包含原申请书中的学号、联系方式或其他个人资料；实测数据上传前须确认采集权限与不可逆匿名化处理。未选择项目开源许可证，仓库可见性不代表已授予通用开源许可。
