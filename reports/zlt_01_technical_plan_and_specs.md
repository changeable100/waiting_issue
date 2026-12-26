# 技术路线、双候选场景规范与双向预测口径梳理报告

汇报人：钟靓童　日期：2026年12月26日

本次工作结合立项申请书、团队《五人详细分工方案》、《zpx/model-development》现有模型代码基线及最新校园实际取餐情况调研，在个人分支 `zlt/technical-plan` 完成了顶层技术路线修订与**“方案 A（现行代码基准）/ 方案 B（校园三级分流实景）”双套独立规范体系**的建立。所有改动严格限定在钟靓童主责的技术规范与决定记录文档内，未修改其他成员分支、根目录运行说明或任何仿真程序代码。

## 已完成内容

1. **建立双候选物理场景独立规范目录（`docs/scenarios/`）**：
   - 针对校园调研核实的最新取餐实况（“外卖柜有位放柜内 → 柜满先放货架同学自找 → 架满排队去窗口”），为兼顾现有代码连续性与汇报请示需要，在 `docs/scenarios/` 下编写汇报对比总表 [`README.md`](../docs/scenarios/README.md)，并分设两个独立子文件夹：
   - **方案 A 子目录（`docs/scenarios/scheme_a_baseline_blocking/`）**：完整对应邹佩希现行 `schema_version 1.0` 纯外卖柜双队列阻塞机制，整理其物理假设、双向预测衔接、`1.0` 字段字典及三级数据/优化指南，确保不改核心代码即可推进。
   - **方案 B 子目录（`docs/scenarios/scheme_b_tiered_overflow/`）**：完整定义“智能柜秒取 → 临时货架自助翻找（耗时随在架堆积量递增） → 人工窗口排队取餐”三级非阻塞分流溢出机制、广义分段等待函数 $t_w$、`schema_version 2.0-draft` 配置扩展草案、三通道分流率指标及“柜+架+窗口”协同配置优化指南。
2. **明确恢复 $T_1 \leftrightarrow T_3$ 双向预测为核心应用功能并划清外部排除边界（`docs/project/PROJECT_PLAN.md`、`ARCHITECTURE.md`）**：
   - 将“已知下单时刻 $T_1$ 预测取餐时刻 $T_3$”与“由期望取餐时刻 $T_3^*$ 反推建议下单时刻 $T_1^*$”正式列为两套方案共有的核心功能，给出“上游配送耗时经验分布 + 末端分时段仿真延迟表”的轻量级正反推计算架构；
   - 将外卖平台骑手路径规划、跨站点转投与全校空间重新选址、错拿丢餐与超时强制清柜明确划出课题研究范围（不再列为后续开发任务）。
3. **落地务实的三级数据来源与合规验证规范（`docs/project/DATA_AND_METRICS.md`、`docs/research/COLLECTION_SPEC.md`）**：
   - 结合申请书三级数据预案，设计以“校园匿名线上问卷（采集点餐时段、手机历史订单配送耗时、步行时长及柜/架/窗口取餐体验耗时）+ 文献参数 + 模拟情景算例”为主力的低门槛标定路线；
   - 明确在缺乏现场排队秒表真值时的合规验证路径（排队论简化特例解析对标 + 蒙特卡洛抽样收敛与稳定性评估），严禁伪造现场观测日志，并规定 80% 预测区间统一采用双侧分位数 `[p10, p90]`。
4. **整理五人分工对照、文献参数审计与汇报请示清单（`docs/project/COLLABORATION.md`、`docs/research/LITERATURE_AND_THEORY.md`、`docs/decisions/DECISION_LOG.md`）**：
   - 保留范厚明等（2023，《系统仿真学报》）上游配送参数摘录与 `prepare_examples.py` 合成假设排雷表；
   - 在 `DECISION_LOG.md` 中将“方案 A vs 方案 B 场景选型”列为向指导教师汇报的首要请示项（`DR-01`），其余五项跨模块衔接议题（`DR-02` 至 `DR-06`）逐一列明预案。

## 代码与文档版本及验证依据

- **基线版本**：基于 `changeable100/waiting_issue` 仓库 `main` 分支（`20d2ece`）维护 `zlt/technical-plan` 分支，交叉核对了 `zpx/model-development`（`499e428`）的 `locker_model/model.py`、`docs/02_contract.md` 及 `data/templates/observations_template.csv`。
- **边界与一致性核验**：
  - 核对 `scheme_a_baseline_blocking/` 全部字段名称与返回结构，确认与现行 `locker_model` `schema_version 1.0` 完全一致；
  - 核对 `scheme_b_tiered_overflow/` 扩展字段，确认保留了 `1.0` 公共顶层结构且三通道分流比例、分段等待公式与校园三级缓冲实况完全对应；
  - 检查与 `main` 分支的文件差异清单，确认仅包含钟靓童主责的 `docs/project/*`、`docs/scenarios/*`、`docs/research/*`、`docs/decisions/*` 及本阶段报告，未触碰 `README.md`、其他成员分支或任何代码文件；全文符合 `AGENTS.md` 报告用语要求。

## 当前局限

1. 方案 A 与方案 B 的最终取舍（单一采用或双机制对比）尚待向指导教师汇报后拍板；在未拍板前，方案 B 的 `schema_version 2.0-draft` 仅作为候选规范草案，尚未在 `locker_model/` 代码中实现。
2. 当前仓库尚无真实校园问卷或抽测样本入库，既有实验结果均为合成数据测试，尚未开展真实参数标定或双向预测误差评估。

## 下一步安排

1. 携带 `docs/scenarios/README.md` 双方案对比表向指导教师汇报，确认最终采用方案 A、方案 B 或双方案对比路线。
2. 根据指导教师意见与团队成员同步 `DR-01` 至 `DR-06` 决定，确定双向预测函数封装位置及是否按方案 B 扩展 SimPy 分支逻辑。
3. 编制可直接发放的北邮学生线上匿名问卷题本，配合陆遥启动三级数据采集与参数生成流程。
