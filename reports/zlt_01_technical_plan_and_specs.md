# 技术路线、统一指标规范与采集方案梳理报告

汇报人：钟靓童　日期：2026年12月25日

本次工作基于仓库 `main` 公共文档基线、`zpx/model-development` 分支现有模型协议（`schema_version 1.0`）、立项申请书、项目存档文献及团队《五人详细分工方案》，在个人分支 `zlt/technical-plan` 完成了研究范围界定、五人分工与交接矩阵对齐、统一指标字典、实地与问卷采集规范、文献依据审计及待评审技术决定清单的编制。本次工作仅涉及技术规范与研究协调文档，未修改或重写 `locker_model/` 仿真代码，未生成或改动任何实测及合成实验结果。

## 已完成内容

1. **明确研究路线与一期/二期任务边界（`docs/project/PROJECT_PLAN.md`）**：梳理“统一基线 → 独立开发 → 数据与模型校准 → 优化及系统联调 → 论文及成果交付”五阶段准入与验收标准；将固定分柜经验仿真、实测标定与留出验证、格口容量与操作位配置优化、正式 HTTP 服务与前端/小程序展示明确为一期核心范围，将由 $T_3$ 反推 $T_1$、上游骑手动态路径规划、满柜跨柜转投与选址、弃单/超时清柜列为后续扩展任务，防止各模块越界修改仿真核心。
2. **对齐五人唯一主责边界与接口交接（`docs/project/ARCHITECTURE.md`、`docs/project/COLLABORATION.md`）**：按《五人详细分工方案》整理五模块唯一主责目录、禁止重复开发边界、五人分支命名（`wzy/system-integration`、`zlt/technical-plan`、`zpx/model-development`、`ly/data-calibration`、`czj/optimization` 及 `integration/model`）和跨模块输入输出交接表，并显式标注陆遥（数据处理、参数标定与实证验证）与陈子吉（排队模型分析与配置优化）的职责调整待团队确认后同步修订旧版 `docs/agents/`。
3. **建立申请书符号与仿真字段统一字典（`docs/project/DATA_AND_METRICS.md`）**：完成申请书变量（$T_1, T_2, T_3, t_1\text{–}t_4, t_0, t_r, t_w, Q_k(t), W(t)$）到观测模板字段与 `locker_model` 输入输出字段的逐项映射；统一规定分钟单位、`[0, horizon_min)` 半开到达窗口、时间积分利用率与满柜占比计算公式、空样本返回 `null` 规则以及 `source_kind` / `provenance` 溯源要求。
4. **制定实地观测与问卷采集规范（`docs/research/COLLECTION_SPEC.md`）**：针对 `data/templates/observations_template.csv` 全部 18 个字段编制完整字段字典、必填性、外部可观测性及缺失留空规则（严禁静默填 `0`）；明确现场蹲点观测与学生匿名问卷的双轨分工、`mixed` 来源逐字段标注要求、按 `observation_date` 严格隔离校准集与留出集的防泄漏红线以及匿名化合规要求。
5. **整理文献理论依据与合成假设审计清单（`docs/research/LITERATURE_AND_THEORY.md`）**：核验并摘录范厚明等（2023，《系统仿真学报》）动态外卖配送模型的定量算例参数、常数假设与适用边界，阐明上游聚类配送导致到柜脉冲性及下游“格口容量—操作终端”两级耦合排队的仿真建模依据；同时对 `prepare_examples.py` 中的情境乘子与三角分布逐项登记为纯工程测试假设，防止在论文中误作实测或文献事实引用。
6. **建立跨模块技术决定与待评审清单（`docs/decisions/DECISION_LOG.md`）**：围绕 `tw` 四指标具名拆分、`T2`/`T3` 计时边界、`pickup_servers` 并发核定、`initial_occupied` 向后兼容扩展建议、`[p10, p90]` 预测区间构造方法及五人分工同步流程形成 `DR-01` 至 `DR-06` 共六项记录。

## 代码与文档版本及验证依据

- **基线版本**：基于 `changeable100/waiting_issue` 仓库 `main` 分支提交 `20d2ece` 建立 `zlt/technical-plan`，并交叉核对了 `zpx/model-development` 分支（提交 `499e428`）中的 `locker_model/model.py`、`prepare_examples.py`、`docs/02_contract.md` 及 `data/templates/observations_template.csv`。
- **一致性核验**：
  - 核对 `DATA_AND_METRICS.md` 与 `COLLECTION_SPEC.md` 中的全部代码字段名、枚举值（`synthetic`/`observed`/`literature`/`mixed`）、16 类 `scenario_id` 命名格式及异常映射（`400`/`422`/`500`），确认与 `locker_model/model.py` 的 `validate_config()`、`simulate()` 及 `docs/02_contract.md` 完全一致。
  - 核对 `COLLECTION_SPEC.md` 的 18 项字段顺序与名称，确认与 `data/templates/observations_template.csv` 表头逐列一致。
  - 核对 `LITERATURE_AND_THEORY.md` 引用的全部公式含义、算例参数和页码，确认与本地存档文献原文一致；核对全文表述，确认遵循 `AGENTS.md` 报告用语要求，未包含任何收件人问候称呼或未经证实的精度与收益结论。

## 当前局限

1. 本次交付的指标拆分、初始占用扩展建议（`DR-04`）、80% 预测区间分位数输出需求（`DR-05`）及五人细化分工同步（`DR-06`）目前处于规范草案与待评审确认状态，尚未经全体成员会签合入 `main`。
2. 仓库内目前仍无真实校园实地观测记录或问卷样本入库，所有既有运行结果（位于 `zpx/model-development`）均基于 `synthetic` 合成配置，尚不能支撑申请书提出的 MAE 3—5 分钟、80% 覆盖率及 10% 等待改善目标的实证检验。
3. 文献库目前仅完成 1 篇上游动态配送核心文献的参数建档，针对校园智能快递柜/外卖柜末端取件行为与天气影响系数的更多公开文献仍需继续补充核验。

## 下一步安排

1. 组织王泽宇、邹佩希、陆遥、陈子吉对 `docs/decisions/DECISION_LOG.md` 中的 `DR-01` 至 `DR-06` 逐项确认，更新决定状态并将确认后的公共文档提交审查合入 `main`，同时协调同步 `docs/agents/` 说明。
2. 配合陆遥按 `COLLECTION_SPEC.md` 落实实地计时记录表、匿名问卷题项与 `data_processing/` 清洗校验规则，跟进团队轮班采集排期。
3. 与邹佩希、陆遥对接 `initial_occupied`（`DR-04`）和双侧预测区间分位数 `p10`/`p90`（`DR-05`）是否纳入下一版模型接口小版本演进。
4. 持续补充校园末端自提柜排队建模与外部天气协变量相关文献记录，完善论文研究背景与方法章节的理论支撑。
