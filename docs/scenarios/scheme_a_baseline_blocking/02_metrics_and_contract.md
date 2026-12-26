# 方案 A（现行代码基准）：指标字典与 `schema_version 1.0` 接口映射

维护模块：技术路线、指标规范与研究协调（钟靓童）  
适用分支契约：`zpx/model-development` 分支 `docs/02_contract.md`（`schema_version: "1.0"`）

本文件定义**方案 A（纯外卖柜双队列阻塞模型）**下的标准变量符号、输入输出字段与统计口径。所有时间与时长单位统一为 **分钟（`min`）**，观测窗口相对时间范围为 `[0, horizon_min)`。

## 一、申请书符号与方案 A 代码字段映射

在方案 A 中，全链路时间关系为：

$$T_2 = T_1 + U, \qquad T_3 = T_2 + D + N + R + P + S_{\text{op}}$$

其中申请书中的笼统等待项 $t_w$ 被拆解为**入柜前满柜投递等待 $D$** 与**取餐前终端排队等待 $P$** 两部分：

| 符号 | 方案 A 物理含义 | 输入/输出字段名 (`schema_version 1.0`) | 约束与统计规则 |
| --- | --- | --- | --- |
| $T_1$ | 学生下单相对时刻 | 输出：`orders[].order_time_min` | `= arrival_min - upstream_min`；未提供 `upstream_min` 时为 `null` |
| $U$ | 下单至骑手抵达柜前的上游配送总耗时 | 输入：`arrival_profiles[][].upstream_min` | 可选非负浮点数；用于支撑 $T_1 \leftrightarrow T_3$ 双向预测 |
| $T_2$ | 订单抵达外卖柜前相对时刻 | 输入/输出：`arrival_min` | `0 <= arrival_min < horizon_min` |
| $D$ | **满柜投递等待时长**（格口已满导致无法入柜的阻塞时长） | 输出：`deposit_wait_min` | `= stored_min - arrival_min`（$\ge 0$）；格口未满时为 `0` |
| $T_{\text{stored}}$ | 订单获得格口并完成入柜时刻 | 输出：`stored_min` | 从该时刻起占用 1 个格口资源 |
| $N$ | 入柜至通知送达延迟（对应申请书 $t_0$） | 输入样本池：`notice_delay_samples_min` | 非空有限非负数组（$\ge 0$） |
| $R$ | 学生收到通知后步行至外卖柜耗时（对应申请书 $t_r$） | 输入样本池：`walk_samples_min` | 非空有限非负数组（$\ge 0$） |
| $T_{\text{stu}}$ | 学生抵达外卖柜前时刻 | 输出：`student_arrival_min` | `= stored_min + N + R` |
| $P$ | **学生取餐终端排队时长**（等待扫码/触屏操作位） | 输出：`student_queue_wait_min` | `= pickup_start_min - student_arrival_min`（$\ge 0$） |
| $S_{\text{op}}$ | 扫码开柜取餐操作服务时长 | 输入样本池：`pickup_service_samples_min`；输出：`pickup_service_min` | 严格大于 `0` |
| $T_3$ | 取餐完成并释放格口与终端时刻 | 输出：`pickup_complete_min` | 格口实际被占用总时长为 `T3 - T_stored = N + R + P + S_op` |

## 二、方案 A 核心汇总评价指标

`predict(config, seed, replications)` 输出的四项等待/延迟分布指标（每项含 `count, mean, p50, p90, p95, max`，零样本时统计量为 `null`）与两项柜体压力指标定义如下：

1. **`deposit_wait_min`（满柜投递等待）**：衡量格口容量 `capacity` 是否充足的直接指标。
2. **`student_queue_wait_min`（学生操作台排队）**：衡量扫码操作终端并发数 `pickup_servers` 是否充足的直接指标。
3. **`total_queue_wait_min`（双端总排队等待）**：`deposit_wait_min + student_queue_wait_min`，代表方案 A 下系统资源受限造成的总附加排队时间（对应申请书 $\min \sum t_w(i)$ 的工程总排队口径）。
4. **`arrival_to_pickup_min`（到柜至取走总驻留延迟）**：`pickup_complete_min - arrival_min`，即 $D + N + R + P + S_{\text{op}}$。
5. **`utilization`（窗口时间加权格口利用率）**：在 `[0, horizon_min)` 内对占用格口数 $Q_k(t)$ 做连续时间积分除以 `capacity * horizon_min`。
6. **`full_time_fraction`（窗口满柜时长占比）**：在 `[0, horizon_min)` 内 `occupied == capacity` 的累计时长除以 `horizon_min`。

## 三、方案 A 待向邹佩希确认的小幅非破坏性扩展项

若选定方案 A，建议仅在保持 `1.0` 兼容的基础上确认两项小扩展：
1. **初始在柜占用 `initial_occupied`**（可选字段，默认 `0`）：消除午晚高峰窗口 `t = 0` 从全空柜启动的初段低估偏差；初始遗留单不计入新到订单等待分布 `count`。
2. **双侧分位数 `p10`（或 `p20`）输出**：便于直接构造对称经验 80% 预测区间 `[p10, p90]`，以及支撑反向预测 $T_3 \to T_1$ 的 80% 准点把握查询（禁止用 `[p50, p90]` 冒充 80% 预测区间）。
