# 总体架构与模块接口规范

维护模块：技术路线、指标规范与研究协调（钟靓童）  
模型协议维护：仿真核心模块（邹佩希）

## 一、五模块协作数据流

系统按职责解耦为五个独立模块，通过带版本号的 UTF-8 JSON 配置文件与 Python 函数接口衔接，禁止前端或优化脚本私自重写一套等待计算逻辑：

```mermaid
flowchart LR
    S["1. 技术规范与口径 (钟靓童)<br/>字段字典 / 采集模板 / 验收标准"] --> P["2. 数据清洗与参数标定 (陆遥)<br/>data_processing/ → data/parameters/"]
    S --> V["实证留出集验证 (陆遥)<br/>research/validation/"]
    RAW["文献参数 / 匿名实地观测 / 问卷 / 合成样本"] --> P
    P -->|"schema_version 1.0 JSON<br/>(拟合集情境参数)"| M["3. SimPy 仿真核心 (邹佩希)<br/>locker_model/ (simulate / predict)"]
    M -->|"统一仿真评估接口"| O["4. 配置优化与敏感性分析 (陈子吉)<br/>optimization/ → results/optimization/"]
    M -->|"predict / trace 输出"| W["5. 正式后端与交互前端 (王泽宇)<br/>backend/ + web/ + miniprogram/"]
    O -->|"候选方案 / 收益 / 约束 JSON"| W
    P -->|"按日期隔离的独立留出集"| V
    M -->|"同口径预测分布"| V
```

## 二、模块输入输出交接矩阵

沿用 `zpx/model-development` 已实现的 `schema_version: "1.0"` 作为共同起点。任何涉及字段含义、单位或必填项的改动必须先记录于 `docs/decisions/DECISION_LOG.md`，由相关主责人共同确认后升级版本号。

| 交接环节 | 交付方 → 接收方 | 核心交付物与接口契约 | 边界约束 |
| --- | --- | --- | --- |
| 规范到全员 | 钟靓童 → 全体成员 | `DATA_AND_METRICS.md`、`COLLECTION_SPEC.md`、`DECISION_LOG.md` | 统一时间单位（分钟）、指标名称、来源标签与统计窗口 |
| 参数到仿真 | 陆遥 → 邹佩希 / 王泽宇 / 陈子吉 | `registry.json` 与分情境 JSON 配置（含 `schema_version`、`source_kind`、`provenance`、`arrival_profiles`、三类延迟样本池） | 缺失情境显式缺失报错，禁止静默回退到晴天或合成参数；留出集日期不进入拟合配置 |
| 仿真到优化 | 邹佩希 → 陈子吉 | `locker_model.simulate`、`predict`、`compare_capacities` | 陈子吉通过修改配置副本中的 `lockers` 调用模型，不直接修改 SimPy 事件流 |
| 仿真到服务 | 邹佩希 → 王泽宇 | `JsonParameterProvider.get_config`、`predict`、异常类型约定 | HTTP 路由、并发限额、超时与带版本缓存由 `backend/` 负责，模型层不耦合 Web 框架 |
| 优化到展示 | 陈子吉 → 王泽宇 | 候选方案 ID、`lockers` 配置、目标等待指标、成本约束、基线对比与参数版本 | 前端直接展示可追溯的优化输出，不在前端另写推荐算法，明确区分合成与实测结论 |
| 验证到材料 | 陆遥 → 钟靓童 / 王泽宇 | 基于 `locker_model.evaluation.evaluate` 的留出集 `n`、`mae_min`、`interval_coverage` 及适用情境报告 | 预测值与观测值必须使用完全相同的等待指标口径；区间须说明构造方法 |

## 三、现行核心调用协议（`schema_version 1.0` 基线）

当前仿真核心与本地原型位于 `zpx/model-development` 分支（详细字段校验规则以该分支 `docs/02_contract.md` 为准）：

```python
from locker_model import predict, simulate, compare_capacities
from locker_model.adapters import JsonParameterProvider

provider = JsonParameterProvider('examples/registry.json')
config = provider.get_config('weekday_clear_lunch_normal')
summary = predict(config, seed=42, replications=20)
trace = simulate(config, seed=42)
variants = compare_capacities(config, [8, 16, 24], seed=42, replications=20)
```

### 服务层与模型层错误映射约定

- **输入结构或数值非法**（模型抛出 `ValueError` / `KeyError` / `TypeError`）：正式后端统一映射为 `HTTP 400`（`INVALID_MODEL_INPUT`）。
- **请求情境无对应参数或尚未采集完成**：正式后端统一映射为 `HTTP 422`（`SCENARIO_NOT_AVAILABLE`），前端明确提示该情境暂无可用参数。
- **运行依赖或未预期内部错误**：正式后端统一映射为 `HTTP 500`，服务端记录内部日志，不向客户端暴露主机路径或堆栈信息。
- **零订单有效窗口**（如空轨迹 `[]`）：返回 `HTTP 200`，各等待指标 `count = 0`，`mean`/`p50`/`p90`/`p95`/`max` 均为 `null`，界面展示“无可用订单样本”，不得渲染为 `0 分钟`。

## 四、待升级协议项（需经评审后演进至 `1.1`）

根据研究需要，以下能力属于下一阶段待扩展协议项，在邹佩希完成实现并更新契约前，调用方不得假设现有 `1.0` 已支持：

1. **窗口初始占用与预热参数**：例如各柜初始占用格口数 `initial_occupied` 及剩余占用时长分布，或显式预热期长度 `warmup_min`（见 `DR-04`）。
2. **多柜分柜样本池或溢出策略扩展**：当前同一配置文件内各柜共用通知、步行、操作延迟样本池，且订单按 `locker_id` 固定投递。
3. **版本溯源元数据**：正式服务响应与优化结果文件中附加 `parameter_version` 与 `model_version` 字段，防止缓存混用过期结果。
