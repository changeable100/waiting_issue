# 实地观测与问卷数据采集规范

维护模块：技术路线、指标规范与研究协调（钟靓童）  
下游对接：数据清洗、参数标定与实证验证模块（陆遥）

本规范定义校园外卖柜实地观测与问卷调查的采样时段、字段字典、缺失值记录规则、匿名化要求及校准/留出集隔离准则，直接对应仓库模板 `data/templates/observations_template.csv` 与仿真输入协议 `schema_version 1.0`。

## 一、采样情境与观测窗口设计

1. **标准情境编码（`scenario_id`）**：按四个维度组合命名，格式固定为 `{day_type}_{weather}_{period}_{week_type}`，与 `examples/registry.json` 完全一致：
   - `day_type`：`weekday`（周一至周五教学日）/ `weekend`（周六、周日；法定调休需单独备注并按实际课表归类）
   - `weather`：`clear`（晴/多云无降水）/ `rain`（降雨或降雪影响出行；降雪须在 `source_reference` 中额外注明具体天气现象）
   - `period`：`lunch`（午高峰，建议基准窗口 `11:00—13:00`，`horizon_min = 120`）/ `dinner`（晚高峰，建议基准窗口 `17:00—19:00`，`horizon_min = 120`）
   - `week_type`：`normal`（常规教学周）/ `exam`（期末考试周或集中复习周）
2. **实事求是覆盖原则**：
   - 团队轮班采集优先保证核心高频情境（如 `weekday_clear_lunch_normal`、`weekday_clear_dinner_normal` 及遇雨日情境）具备**至少 2 个以上不同观测日期**（以便按日划分拟合集与独立留出集）。
   - 未采集到真实样本的情境（如观测期内未遇考试周降雨）保持空缺，由参数提供器显式报 `SCENARIO_NOT_AVAILABLE`，**严禁用其他情境乘经验系数伪造为实测数据**。

## 二、观测模板 18 字段完整字典（`observations_template.csv`）

所有时刻字段在原始记录阶段统一记录当日精确到秒的时间戳（`HH:MM:SS`）或相对于 `window_start` 的分钟数（浮点数，保留至小数点后 2—4 位）；同一批次文件内格式必须统一并在清洗脚本中标准化为相对分钟。

| 序号 | 字段名 | 类型 / 格式 | 必填性 | 采集定义与口径要求 | 缺失处理规则 |
| --- | --- | --- | --- | --- | --- |
| 1 | `anonymous_order_id` | 字符串 | 必填 | 单日单柜内唯一的匿名流水号（如 `20261115-A-001`），严禁包含真实取件码或手机号尾号 | 不可缺失 |
| 2 | `observation_date` | `YYYY-MM-DD` | 必填 | 实地观测自然日，作为拟合集与留出集按日隔离的唯一分组键 | 不可缺失 |
| 3 | `window_start` | `HH:MM` | 必填 | 本次连续观测窗口起点（如 `11:00` 或 `17:00`），对应仿真相对时刻 `t = 0` | 不可缺失 |
| 4 | `weather` | 枚举字符串 | 必填 | 取值 `clear` 或 `rain`（窗口内天气突变须在备注记录起止时刻） | 不可缺失 |
| 5 | `day_type` | 枚举字符串 | 必填 | 取值 `weekday` 或 `weekend` | 不可缺失 |
| 6 | `is_exam_week` | 布尔 / 枚举 | 必填 | 取值 `false`/`true`（清洗映射为 `normal`/`exam`） | 不可缺失 |
| 7 | `locker_id` | 字符串 | 必填 | 匿名化或标准化柜体组编号（如 `A`、`B`），与配置 `lockers[].id` 一致 | 不可缺失 |
| 8 | `locker_capacity` | 正整数 | 必填 | 该柜体当日可用总格口数 $S$（若部分格口故障停用，记录实际可用格口并在备注说明） | 不可缺失 |
| 9 | `initial_occupied` | 非负整数 | 必填 | `window_start` 时刻柜内**已占用**的格口数（满足 `0 <= initial_occupied <= locker_capacity`） | 现场盘点或屏幕读取；确无法读取时留空并记录原因，禁止填 `0` |
| 10 | `order_time` | 时刻 / 相对分钟 | 可选 | 学生下单时刻 $T_1$（外部蹲点通常不可见，仅在受访学生自愿查看订单页配合登记时填写） | **不可见时留空**，禁止填 `0` 或猜测 |
| 11 | `arrival_time` | 时刻 / 相对分钟 | 核心必填 | 骑手携带该单抵达外卖柜前的时刻 $T_2$（一骑手同时投递多单时逐单记录或按批次加序号） | 若仅观测取件端未观测投递端则留空，该行仅用于提取取件侧样本 |
| 12 | `stored_time` | 时刻 / 相对分钟 | 核心必填 | 骑手获得格口、放入餐品并关门完成的时刻 $T_{\text{stored}}$（无满柜阻塞时与 `arrival_time` 相差仅投递动作耗时，需在清洗规范中统一界定，见 `DR-02`） | 未观测到时留空 |
| 13 | `notice_time` | 时刻 / 相对分钟 | 可选 | 系统发出取件短信/微信通知时刻（外部蹲点不可见，需结合受访者配合或实测抽样获取） | **不可见时留空**，禁止填等于 `stored_time` |
| 14 | `student_arrival_time` | 时刻 / 相对分钟 | 取件端必填 | 取餐学生步行抵达外卖柜区域（准备操作或加入操作台队尾）的时刻 | 未追踪到对应取餐事件时留空 |
| 15 | `pickup_start_time` | 时刻 / 相对分钟 | 取件端必填 | 学生轮到屏幕/扫码终端开始扫码或输入取件码的时刻（无排队时等于 `student_arrival_time`） | 未观测到时留空 |
| 16 | `pickup_complete_time` | 时刻 / 相对分钟 | 取件端必填 | 柜门打开、学生取出外卖并离开终端/释放格口的时刻 $T_3$（必须严格晚于 `pickup_start_time`） | 未观测到时留空 |
| 17 | `source_kind` | 枚举字符串 | 必填 | 单行原始来源细分标签：`observed_field`（现场计时观测）、`observed_paired`（现场+受访者核对通知/下单时刻）、`questionnaire`（问卷自报）、`literature`（文献提取） | 不可缺失 |
| 18 | `source_reference` | 字符串 | 必填 | 记录采集批次编号、班次记录员代号及操作终端并发数（如 `batch01;pickup_servers=2`） | 不可缺失 |

> **柜体并发终端数补充要求**：`observations_template.csv` 表头未单独设 `pickup_servers` 列，现场采集员必须在每批次元数据表及 `source_reference` 中明确记录该柜可同时扫码/输码的独立终端数 `pickup_servers`（正整数），供陆遥写入 `lockers[].pickup_servers`。

## 三、实地蹲点观测与学生问卷的分工衔接

由于外部观察者难以在不开箱的情况下将“某骑手存入的包裹”与“十几分钟后某学生取走的包裹”逐一精确配对，允许采用**双轨采集法**并在参数生成时如实标注 `source_kind`：

1. **现场蹲点观测（`observed_field`）**：
   - **投递侧记录**：完整记录窗口 `[0, horizon_min)` 内每一单骑手到柜时刻 `arrival_time` 与入柜完成时刻 `stored_time`，直接构建真实的日内集中到达轨迹 `arrival_profiles` 并测量真实满柜阻塞 `deposit_wait_min`。
   - **取件操作侧记录**：完整记录到柜学生的 `student_arrival_time`、`pickup_start_time`、`pickup_complete_time`，直接提取无主观偏差的操作服务时长样本池 `pickup_service_samples_min` 与终端排队实测分布 `student_queue_wait_min`。
   - **配对驻留观测（在条件允许时）**：对格口透明视窗或经学生自愿配合核对入柜通知时刻的样本（`observed_paired`），获取精确的 `notice_delay_samples_min`、`walk_samples_min` 及整单 `arrival_to_pickup_min`。
2. **校园匿名问卷调查（`questionnaire`）**：
   - 专门补充外部蹲点无法大规模配对的学生侧行为变量：收到取件通知后的响应与步行到柜耗时分布（分晴天/雨天、宿舍/教学楼出发）、是否习惯在收到通知前提前下楼、高峰期主观可接受等待阈值等。
   - **严禁混同规则**：问卷自报时长存在回忆取整偏差（如常报 5、10 分钟），原始文件必须单独存放；当与现场观测轨迹组合成仿真配置 JSON 时，顶层 `source_kind` 必须设为 `"mixed"`，并在 `provenance` 中明确写出：*“到达轨迹与操作时长来自现场实测，步行时长样本池来自匿名问卷（样本量 N=...）”*。

## 四、清洗校验与校准/留出集划分规则（交接陆遥）

1. **清洗程序必检项（`data_processing/`）**：
   - 主键唯一性：同一 `(observation_date, window_start, locker_id)` 内 `anonymous_order_id` 不得重复。
   - 时序单调性：凡非空字段须满足 `order_time <= arrival_time <= stored_time <= notice_time` 且 `student_arrival_time <= pickup_start_time < pickup_complete_time`（若学生提前到柜等骑手，会出现 `student_arrival_time < stored_time`，清洗脚本不得静默丢弃或截断为零，须单独统计该类样本占比并输出到问题清单报告）。
   - 容量合法性：`0 <= initial_occupied <= locker_capacity`，`locker_capacity >= 1`。
2. **按日期严格隔离（防数据泄漏红线）**：
   - 同一 `observation_date` 的全部记录必须整体划归**参数校准集（Calibration Set）**或整体划归**独立留出验证集（Holdout Validation Set）**。
   - 严禁将同一天同一高峰窗口的订单随机按行拆分为训练集与测试集（因为同窗口订单共享柜位拥堵状态，按行随机拆分会造成严重自相关泄漏）。
   - 留出集数据在模型调参与样本池构建阶段封存，仅在 `research/validation/` 中调用 `locker_model.evaluation.evaluate` 计算同口径 MAE 与区间覆盖率。

## 五、匿名化与伦理合规清单

- 现场观测仅记录柜体公共状态变化时刻与匿名序号，**不拍摄人脸、不拍外卖面单姓名电话、不记录真实取件码**。
- 问卷首页须明示“仅用于大创学术研究、全匿名不收集学号姓名手机号、可随时退出”。
- 任何原始表格在进入 Git 分支（`ly/data-calibration`）前，由陆遥执行脱敏自检、钟靓童复核字段合规性。
