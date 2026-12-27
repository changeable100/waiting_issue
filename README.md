# 校园外卖柜模型开发

负责人：邹佩希。依据《校园外卖柜优化建模与仿真》立项申请书中的“模型构建与编程实现”分工，本仓库交付可独立运行的模型、参数对接接口、验证工具及逐步报告。具体子模块划分属于本次实施建议，尚未代替团队确认。原申请书未修改。

## GitHub分支

项目仓库为 [changeable100/waiting_issue](https://github.com/changeable100/waiting_issue)。`main` 维护团队公共介绍与方案，`zpx/model-development` 保存本人的开发内容。公共文档见 [main的项目文档](https://github.com/changeable100/waiting_issue/tree/main/docs/project)，分支与后续提交说明见 `docs/04_repository.md`。

本机后续开发和提交统一在 `D:\Waiting\waiting_issue` 进行，旧开发目录已删除，本地演示服务已迁移至本目录。

```powershell
git clone --branch zpx/model-development https://github.com/changeable100/waiting_issue.git
```

## 开发步骤与当前状态

| 步骤 | 交付与验收 | 状态 |
| --- | --- | --- |
| 1 职责和指标 | 建立职责边界、时序和等待指标定义 | 已完成，见 reports/01_scope.md |
| 2 仿真模型 | SimPy 有限柜位、投递排队、通知步行、取餐操作、释放及轨迹 | 已完成，见 reports/02_model.md |
| 3 参数和服务接口 | 可替换情境配置、多次仿真、容量敏感性接口、误差评价接口 | 已完成，见 reports/03_interfaces.md |
| 4 工程验证和实验 | 手算案例、边界和守恒测试、16 类合成场景及 3 组容量 | 已完成，见 reports/04_validation.md |
| 5 本地网页演示 | 场景选择、容量调整、模型调用、曲线与统计、JSON导出 | 已完成，见 reports/05_local_web.md |
| 6 GitHub协作 | main公共文档、个人开发分支、上传检查与协作说明 | 已完成，见 reports/06_github_collaboration.md |
| 7 开发目录统一 | 文件比对、依赖与服务迁移、旧目录清理 | 已完成，见 reports/07_workspace_migration.md |
| 8 真实数据校准 | 接收团队数据、按日期划分训练集和验证集、校准与检验 | 待真实数据，未完成 |
| 9 团队联调和论文实验 | 与正式后端、优化及论文成员联调，确认口径，生成正式图表 | 待团队模块，未完成 |

## 打开演示界面

双击本目录 `Start_Demo.cmd`，将启动本机服务并打开浏览器。电脑需安装 Python 3.10 以上；本交付包已包含 SimPy 依赖。也可在本目录运行：

```powershell
python web_server.py --open
```

打开 [本地仿真实验台](http://127.0.0.1:8765/)。服务已启动时直接访问即可，不必重复启动；手动启动的终端需保持打开，按 Ctrl+C 可停止。若端口被其他程序占用，可用 `python web_server.py --port 8766 --open`。直接双击 HTML 文件不能运行模型。

页面支持16类情境、每柜1—200格、重复1—100次及随机种子。首次打开自动运行默认场景；条件修改后需点击运行，结果上方保留实际运行条件。卡片与分位数汇总多次仿真，占用曲线展示首轮轨迹。可导出完整运行JSON。

`web_server.py` 是仅监听127.0.0.1的本地演示适配层，不取代正式Flask服务与微信小程序。页面无外部字体、图表库或网络服务依赖。当前全部为合成数据，未接入真实预测或最优容量推荐。迁移见 `docs/03_local_web.md`。

## 运行

Python 3.10 以上。首次在本目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py test
.\.venv\Scripts\python.exe run.py demo
.\.venv\Scripts\python.exe run.py predict --config examples/synthetic_config.json --seed 42 --replications 20
```

本地交付环境已把 SimPy 4.1.1 安装到项目 `.deps`，`run.py` 会自动加载；GitHub不提交该依赖目录，其他电脑或从GitHub克隆后需按上述虚拟环境方式安装。依赖不写入用户系统环境。

`examples/` 是明确标记的合成数据；`prepare_examples.py` 可重建。`results/experiments.csv` 是便于 Excel 打开的实验表，`experiments.json` 包含分布和来源，`single_run.json` 包含逐订单记录与 Qk(t) 轨迹。重复执行使用相同种子，结果应一致。请勿把合成结果用于证明真实精度或真实扩容收益。

## 模型约定

所有时间为分钟，以正式观测窗口起点为 0。可用 `warmup_min` 和负的 `arrival_min` 输入峰前订单，形成正式窗口开始时的占用和队列。初始已有订单从仿真起点计入柜体，也可从空柜开始。到达窗口结束后继续运行直到已到订单全部取走。取餐操作位用于表示扫码开柜等操作的并发限制，数量与服务时间仍需观测支持。详见[模型接口](docs/02_contract.md)。

三项等待分别输出：`deposit_wait_min` 是骑手满柜投递等待；`student_queue_wait_min` 是学生到柜后的操作排队；`total_queue_wait_min` 为两者之和。总延迟 `arrival_to_pickup_min` 还包含通知、步行和取餐操作。新增的操作服务时间不能直接隐入申请书 tw。T2 定义为到柜时刻，入柜时刻单列；未给上游配送时长时，T1 相关字段返回 null。

`pickup_service_min` 和 `student_total_stop_min` 可分别对照现场采集的取餐操作时间和柜前总停留。后者从学生到柜开始，包含学生排队与操作。

用下面的命令对比原配置、秒级取餐、单人操作和窗口初始积压。秒级取餐参考资料包 L01/S01 的量级，实验取值与积压条件均为假设。

```powershell
python run.py pickup-sensitivity --seed 42 --replications 20 --output results/pickup_sensitivity.json
```

占用率、满柜时间占比和队列峰值均以正式窗口 `[0, horizon_min)` 为统计范围。等待分布按订单是否在正式窗口到柜选取样本，窗口末尾到达的订单继续排空，按实际完成时刻统计完整等待。轨迹保留三个阶段，同一柜体在同一时刻的多个状态以最后一个状态计算占用和峰值。

结果中的 p50/p90/p95 是多次仿真订单的经验分位数；`run_mean_distribution` 是各次运行均值的分布。它们均不是统计置信区间，也没有完成真实预测区间校准。

## 对接与阶段检查材料

当前五人职责、文件归属、交接和验收见 [五人详细分工方案](docs/project/FIVE_MEMBER_PLAN.md)，可下载 [Word原件](docs/project/五人详细分工方案.docx)。王泽宇负责系统集成，钟靓童负责技术规范，邹佩希负责仿真核心，陆遥负责数据与验证，陈子吉负责优化；对应 `docs/agents/` 已同步。技术方案的选择和接口扩展仍需结合钟靓童技术分支评审，本次更新不表示新增功能已经实现。

先阅读 [开发边界](docs/01_scope_and_plan.md) 与 [统一接口](docs/02_contract.md)。`docs/agents/` 中按成员分别准备了可以直接复制给 agent 的任务说明。`reports/` 中七份逐步报告对应七个已完成步骤，`reports/00_teacher_summary.md` 是阶段汇总。

仿真资源语义参考 [SimPy 官方共享资源说明](https://simpy.readthedocs.io/en/stable/simpy_intro/shared_resources.html)；依赖锁定为 4.1.1。未引用申请书里的未核验市场数字作为实验事实。
