# 数据规范与统一指标字典

维护模块：技术路线、指标规范与研究协调（钟靓童）

本字典统一规定采集、清洗、仿真、优化、前后端界面与论文撰写中的变量符号、代码字段、物理含义、时间单位与统计窗口口径。数据、模型、优化、展示和论文必须使用完全一致的含义与单位；如需修改任何指标定义，须经团队评审并同步升级接口契约。

## 一、全局时间与单位基准

1. **统一时间单位**：仿真输入、输出指标与论文对比表统一使用 **分钟（`min`）**，保留有限非负浮点数（上游反推的下单相对时刻 `order_time_min` 可为负数，表示在观测窗口开始前已下单）。
2. **相对时间原点**：每个观测窗口以窗口起始时刻 `window_start`（如午峰 `11:00`、晚峰 `17:00`）为相对时刻 `0`，到达窗口长度为 `horizon_min`（当前基准为 `120` 分钟，即 `[0, 120)`）。
3. **半开区间约定**：订单到柜时刻满足 `0 <= arrival_min < horizon_min`；恰好在 `arrival_min == horizon_min` 到达的订单归入下一观测窗口。

## 二、申请书数学符号与仿真引擎字段映射表

立项申请书中的总延迟关系写为 $T_3 = T_1 + t_1 + t_2 + t_3 + t_4 + t_0 + t_r + t_w$，其中单一符号 $t_w$ 同时涵盖了“满柜造成的等待”与“柜前取件排队”。为消除因果循环（已占格口的订单若因满柜而无法被取走会导致死锁），工程模型将两类资源排队严格拆分为**骑手投递格口排队**与**学生取餐终端排队**。完整映射关系如下：

### 1. 时间节点与过程时长变量

设单笔订单的上游配送总时长为 $U = t_1 + t_2 + t_3 + t_4$，投递等待为 $D$，通知延迟为 $N$，学生步行时长为 $R$，取餐操作台排队为 $P$，扫码开柜操作耗时为 $S_{\text{op}}$，则严格满足：

$$T_2 = T_1 + U, \qquad T_3 = T_2 + D + N + R + P + S_{\text{op}}$$

| 申请书符号 | 物理含义与边界定义 | 观测模板字段 (`observations_template.csv`) | 模型输入/输出字段 (`schema_version 1.0`) | 口径说明与评审状态 |
| --- | --- | --- | --- | --- |
| $T_1$ | 学生下单时刻 | `order_time` | 输出：`order_time_min`（`= arrival_min - upstream_min`） | 当 `upstream_min` 缺失时输出 `null` |
| $U = t_1+t_2+t_3+t_4$ | 下单至骑手到柜的上游总耗时（接单+备餐+拼单等待+骑行至柜前） | 由 `arrival_time - order_time` 导出 | 输入：`arrival_profiles[][].upstream_min`（可选） | `t4` 截止到骑手抵达柜前，**不含**满柜等待时长，防止与 $D$ 重复计时 |
| $T_2$ | **订单到柜时刻**（骑手携带外卖抵达外卖柜前的时刻） | `arrival_time` | 输入/输出：`arrival_min` | 当前定义为“到柜”而非“入柜”（待 `DR-02` 最终确认） |
| $T_{\text{stored}}$ | **订单入柜时刻**（获得空闲格口并完成存件关门的时刻） | `stored_time` | 输出：`stored_min` | 满足 `stored_min = arrival_min + deposit_wait_min` |
| $t_0$（记为 $N$） | 入柜完成至系统发出/学生感知取件通知的延迟 | `notice_time - stored_time` | 输入样本池：`notice_delay_samples_min`（$\ge 0$） | 从经验样本池有放回抽样 |
| $t_r$（记为 $R$） | 收到通知后学生步行至外卖柜前的时长 | `student_arrival_time - notice_time` | 输入样本池：`walk_samples_min`（$\ge 0$） | 当前假设收到通知后出发；提前出发情形若观测到负差值需在清洗报告单列说明 |
| $T_{\text{stu}}$ | 学生抵达外卖柜前时刻 | `student_arrival_time` | 输出：`student_arrival_min` | 满足 `student_arrival_min = stored_min + N + R` |
| $T_{\text{op\_start}}$ | 学生轮到屏幕/扫码终端开始取餐操作的时刻 | `pickup_start_time` | 输出：`pickup_start_min` | 满足 `pickup_start_min = student_arrival_min + P` |
| $S_{\text{op}}$ | 扫码/输取件码、柜门弹开、取餐关门的操作服务时长 | `pickup_complete_time - pickup_start_time` | 输入样本池：`pickup_service_samples_min`（$> 0$）；输出：`pickup_service_min` | 必须严格大于 0；申请书原公式未单列此项，模型显式计入 |
| $T_3$ | **取餐完成并释放格口时刻** | `pickup_complete_time` | 输出：`pickup_complete_min` | 该时刻同时释放 1 个操作位与 1 个柜体格口（待 `DR-02` 确认） |

### 2. 核心等待、延迟与资源压力指标

**统一表述要求**：任何界面、优化方案表和论文图表不得笼统只写“等待时间 $t_w$”，必须明确指明对应下列哪一个具体指标（推荐研究主口径见 `DR-01`）：

| 代码输出字段 | 中文标准名称 | 精确计算公式 | 对应瓶颈资源 | 使用场景与解释 |
| --- | --- | --- | --- | --- |
| `deposit_wait_min` | **骑手投递等待时长**（$D$） | `stored_min - arrival_min` | 柜体格口容量 `capacity`（$S$） | 格口满载（$Q_k(t) = S$）导致的入柜阻塞；**直接反映增减格口容量的效果** |
| `student_queue_wait_min` | **学生取餐操作排队时长**（$P$） | `pickup_start_min - student_arrival_min` | 取餐操作终端数 `pickup_servers` | 多名学生同时到柜争用屏幕/扫码位导致的排队；扩容格口不一定降低此项，甚至可能因集中入柜而微升 |
| `total_queue_wait_min` | **系统双端总排队等待时长**（$D + P$） | `deposit_wait_min + student_queue_wait_min` | 格口容量 + 操作终端并发数 | 衡量一笔订单在柜端遭遇的全部资源排队阻塞总和 |
| `arrival_to_pickup_min` | **到柜至取走总驻留延迟** | `pickup_complete_min - arrival_min`（即 $D + N + R + P + S_{\text{op}}$） | 全流程综合 | 反映餐品从抵达到被取走的总耗时；其中 $N + R + S_{\text{op}}$ 属于非排队固有流程耗时 |
| `order_to_pickup_min` | **下单至取走全链路总时长** | `pickup_complete_min - order_time_min`（即 $T_3 - T_1$） | 上游配送 + 柜端全流程 | 仅在提供 `upstream_min` 时非空，供学生端理解从点餐到拿到餐的全程耗时 |
| `utilization` | **窗口时间加权格口利用率** | $\frac{1}{S \cdot H}\int_0^H Q_k(t)\,\mathrm{d}t$ | 柜体格口容量 `capacity`（$S$） | 在到达窗口 $[0, H)$ 内对占用格口数做连续时间积分，取值 $[0, 1]$；**严禁对离散事件快照直接取算术平均** |
| `full_time_fraction` | **窗口满柜时长占比** | $\frac{1}{H}\int_0^H \mathbb{I}[Q_k(t) = S]\,\mathrm{d}t$ | 柜体格口容量 `capacity`（$S$） | 在 $[0, H)$ 内格口处于完全占满状态的时间比例，取值 $[0, 1]$ |
| `max_delivery_queue` | 峰值等柜位订单数 | $\max_t Q_{\text{delivery}}(t)$ | 柜体格口容量 | 单次轨迹中柜外积压等待入柜的最大订单数（不含已入柜订单） |
| `max_pickup_queue` | 峰值排队取餐学生数 | $\max_t W_{\text{queue}}(t)$ | 取餐操作终端数 | 单次轨迹中等候操作终端的最大排队人数（**不含**正在终端前操作的学生） |

## 三、统计窗口、分位数与数据溯源规则

1. **排空期与统计范围**：
   - **订单级等待指标**（上述四个 `*_min` 指标）：对 `[0, horizon_min)` 内到达的全部订单统计，仿真持续运行至所有该窗口订单全部取走（排空完成时刻 `drain_complete_min`），避免截断高负载窗口末尾等待最久的订单。
   - **柜体级时间积分指标**（`utilization`、`full_time_fraction`）：仅在正式到达窗口 `[0, horizon_min)` 内积分，避免窗口结束停止新到单后的自然排空期人为拉低高峰利用率。
   - **初始状态偏差说明**：现行 `schema_version 1.0` 默认 `t = 0` 时为空柜（`occupied = 0`）；后续实证阶段须结合观测模板中的 `initial_occupied` 引入初始在柜订单或预热期（见 `DR-04`）。
2. **分布统计量与空样本约定**：
   - 每个等待指标输出 `{count, mean, p50, p90, p95, max}`，其中分位数采用线性插值经验分位数。
   - **空样本处理**：当 `count == 0` 时，`mean`、`p50`、`p90`、`p95`、`max` 必须全部为 `null`，严禁填 `0`。
   - **分位数与预测区间区分**：单次或多轮仿真的经验分位数 `[p50, p90]` **不能**直接宣称为“80% 置信区间”或“80% 预测覆盖率区间”。实证评估 `interval_coverage` 时，须由数据验证模块明确给出预测区间 `[lower_min, upper_min]` 的对称/非对称分位构造定义（如经验预测分布的 `[p10, p90]`），并在独立留出集上实测覆盖比例。
3. **数据来源标签（`source_kind` 与 `provenance`）**：
   - `synthetic`：纯合成测试数据（如 `prepare_examples.py` 生成的 16 类测试配置），仅用于工程联调与方法演示。
   - `observed`：全部关键输入均来自 BUPT 校园获准采集并匿名化的实地观测记录。
   - `literature`：参数直接取自经核验的公开发表学术文献或公开数据集。
   - `mixed`：融合了实地观测、问卷自报、文献参数或局部模拟补全的混合配置；**必须在 `provenance` 及配套说明中逐字段列明各自来源与变换公式**，不得笼统标注为“真实数据”。
4. **隐私与合规红线**：
   - 仅上传已获采集许可并完成不可逆匿名化的数据；严禁入库姓名、学号、手机号、邮箱、真实取件码、可识别个人日常作息的连续轨迹、原立项申请书个人信息页以及外卖柜运营方未授权原始后台日志。
