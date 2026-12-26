# 方案 B（校园调研实景）：指标字典与 `schema_version 2.0-draft` 协议草案

维护模块：技术路线、指标规范与研究协调（钟靓童）  
状态：候选扩展契约草案（待指导教师与邹佩希确认后定稿；确认前不要求其他成员提前按此改代码）

所有时间与时长单位统一为 **分钟（`min`）**，相对时刻以观测窗口起点 `window_start` 为 `0`，到达窗口为 `[0, horizon_min)`。

## 一、方案 B 配置输入协议扩展草案（`schema_version: "2.0-draft"`）

在保留 `1.0` 既有顶层字段（`source_kind`、`provenance`、`horizon_min`、`arrival_profiles`、`notice_delay_samples_min`、`walk_samples_min`）不变的基础上，对站点资源 `lockers[]` 与服务时长样本池作如下清晰扩展：

| 字段路径 | 类型与约束 | 含义说明 |
| --- | --- | --- |
| `lockers[].id` | 唯一非空字符串 | 取餐站点标识（如 `"A"`） |
| `lockers[].capacity` | 正整数（$\ge 1$） | **第一级：智能外卖柜可用格口数 $S_{\text{cab}}$** |
| `lockers[].pickup_servers` | 正整数（$\ge 1$） | 第一级外卖柜扫码/触屏开柜并发终端数 |
| `lockers[].shelf_capacity` | 非负整数（$\ge 0$） | **第二级：临时货架最大可放置份数 $S_{\text{shelf}}$**（设为 `0` 时退化为“柜满直接排窗口”两级模型） |
| `lockers[].shelf_search_servers` | 正整数（$\ge 1$） | 货架前可同时站立翻找小票的最大并发学生数（如 `3` 或 `4`） |
| `lockers[].window_servers` | 正整数（$\ge 1$） | **第三级：人工接应递餐窗口并发服务通道数 $c_{\text{win}}$**（如 `1` 或 `2`） |
| `lockers[].initial_cabinet_occupied` | 可选非负整数（默认 `0`） | `t = 0` 时外卖柜内已占用格口数（$\le \text{capacity}$） |
| `lockers[].initial_shelf_occupied` | 可选非负整数（默认 `0`） | `t = 0` 时货架上已堆放份数（$\le \text{shelf\_capacity}$） |
| `pickup_service_samples_min` | 正数数组（$> 0$） | 第一级：外卖柜扫码弹门取走耗时样本池（单位：分钟） |
| `shelf_search_base_samples_min` | 正数数组（$> 0$） | 第二级：货架少量包裹时的基础自助翻找耗时样本池（单位：分钟） |
| `shelf_congestion_slope_min` | 非负浮点数（$\ge 0$，默认 `0`） | 货架每多堆积 1 份外卖增加的边际翻找分钟数 $\beta_{\text{shelf}}$ |
| `window_service_samples_min` | 正数数组（$> 0$） | 第三级：窗口报手机号核对查找并递出一单的服务耗时样本池（单位：分钟） |
| `window_congestion_slope_min` | 非负浮点数（$\ge 0$，默认 `0`） | 窗口积压区每多 1 份外卖增加的边际人工查找分钟数 $\beta_{\text{win}}$ |

---

## 二、方案 B 逐单与汇总输出指标字典

### 1. 逐单轨迹核心字段（`orders[]`）

每笔订单除保留 `id`、`locker_id`、`order_time_min`（$T_1$）、`arrival_min`（$T_2$，同时也是投递完成时刻）、`student_arrival_min`、`pickup_start_min`、`pickup_complete_min`（$T_3$）外，明确记录所属通道与等待分解：

| 输出字段 | 类型 | 精确定义与计算公式 |
| --- | --- | --- |
| `assigned_tier` | 枚举字符串 | `"cabinet"`（进外卖柜）/ `"shelf"`（放临时货架）/ `"window"`（进窗口排队区） |
| `Pure_queue_wait_min` | 非负浮点数 | 学生抵达取餐点后等待轮到终端/货架站位/人工窗口的纯排队时长：`pickup_start_min - student_arrival_min` |
| `pickup_service_min` | 正浮点数 | 实际取餐动作时长：`pickup_complete_min - pickup_start_min`（对应扫码开柜、货架翻找或窗口找餐递出） |
| `effective_wait_tw_min` | 非负浮点数 | **广义等待惩罚 $t_w$**（对应申请书目标函数）：`pure_queue_wait_min + max(0, pickup_service_min - mean_cabinet_service_min)`，衡量相比“进柜秒取”多耽误的全部时间 |
| `arrival_to_pickup_min` | 正浮点数 | 到站至取走总驻留时长 $T_3 - T_2$：`notice + walk + pure_queue_wait_min + pickup_service_min` |
| `order_to_pickup_min` | 正浮点数 / `null` | 下单至拿到外卖全程总时长 $T_3 - T_1$（供 $T_1 \leftrightarrow T_3$ 双向预测直接评估） |

### 2. 系统汇总指标（`metrics` 与站点分流压力 `lockers[]`）

1. **三通道分流比例（反映外卖溢出程度与错拿/失温风险暴露）**：
   - `cabinet_share`：进入第一级外卖柜的订单占比（理想目标：尽可能高）；
   - `shelf_share`：因满柜溢出至第二级临时货架自找的订单占比；
   - `window_share`：因柜与架双满溢出至第三级窗口排队的订单占比；
   - 恒满足 `cabinet_share + shelf_share + window_share == 1.0`（零订单时为 `null`）。
2. **等待与延迟分布指标**（均输出 `count, mean, p10, p50, p90, p95, max`）：
   - `effective_wait_tw_min`：全体订单的广义等待惩罚 $t_w$ 分布（**优化主目标 $\min \sum t_w(i)$**）；
   - `pure_queue_wait_min`：全体学生的纯排队等待时长分布；
   - `window_only_wait_min`：仅针对落入第三级窗口通道学生的窗口排队 + 找餐等待分布（反映最差体验人群的排队严重度）；
   - `arrival_to_pickup_min`：到站至取走总延迟分布。
3. **三级空间利用率与满载占比（`[0, horizon_min)` 连续时间积分）**：
   - `cabinet_utilization` / `cabinet_full_fraction`：外卖柜时间加权利用率与满柜时长占比；
   - `shelf_utilization` / `shelf_full_fraction`：临时货架时间加权利用率与满架时长占比；
   - `max_window_queue`：窗口前峰值排队学生人数 $\max_t W_{\text{win}}(t)$。
