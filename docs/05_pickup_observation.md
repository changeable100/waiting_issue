# 柜前取餐证据与现场采集

本页摘录《外卖柜等待研究_资料包》中能用于仿真和采集的材料。证据编号沿用资料包原表，链接保留其来源记录。公开材料来自不同地点和计时口径，主要用于确定待测变量和设计场景。资料包的现场观测表为空，以下数字均未作为本校模型的观测参数。

## 可以用于建模的证据

| 资料包条目 | 记录内容 | 模型用途与限制 |
| --- | --- | --- |
| L01–L03 / S01 | 杭州某写字楼 42 格柜午高峰未满，单次扫码、开柜和取餐为秒级；报道另有约 5–10 分钟的说法，起止时点不清楚。 | 秒级操作用于敏感性试验。测试使用的 5、10、15 秒是试验值。5–10 分钟无法对应柜前排队或操作参数。 [钱江晚报现场报道](https://qjwb.tidenews.com.cn/html/2021-08/20/content_3954706.htm) |
| L15 / S03 | 长沙某写字楼午间狭小空间内，骑手和消费者同时使用柜体，半小时使用 50 余次。 | 优先观测同时操作人数和动线；半小时使用次数包含不同操作，无法作为学生或骑手单独的到达率。 [三湘都市报现场报道](https://baijiahao.baidu.com/s?id=1777548327950648063) |
| L10–L12 / S09、S12、S16 | 外地高校有满柜后改放地面的案例。资料包另列匿名自述约 2–6 分钟找餐。 | 采集本校满柜后实际投放位置，区分柜前排队与架上或地面翻找。翻找时间只作为溢出场景的量级参考。目前仿真沿用骑手等待空格。 [湖南高校报道](https://www.163.com/dy/article/K8NPTVKI0550HXM1.html) · [北京高校报道](https://www.sohu.com/a/1117515701_163278) |
| L19–L20 / S17、S18 | 雨天存餐信息缺失、暴雨雷击损坏柜体，投诉个案报告等待约 30 分钟。 | 用于设计故障或中断压力场景。个案无法估计故障概率、正常雨天等待或取餐完成耗时分布。 [存餐记录异常](https://tousu.sina.com.cn/complaint/view/17402321485) · [设备故障](https://tousu.sina.com.cn/complaint/view/17399203354) |
| L39 / S39、S40 | 包内来源报告上海某站点、新加坡降雨期间订单量约增加四成。 | 需求侧压力情境的参考，观测单位是配送订单量，无法直接用于本校单柜雨天到达倍率。 [上海站点报道](https://static.nfnews.com/content/202606/25/c12561689.html) · [新加坡报道](https://www.8world.com/singapore/wet-weather-food-delivery-2906871) |

## 采集和模型对接

使用[柜前取餐模板](../data/templates/pickup_observations_template.csv)记录一行一次匿名取餐尝试。`site_id` 和 `locker_id` 使用项目内编码。窗口、日期、时段、天气和柜号用于分组。同一柜点跨多个日期采集，覆盖高峰和平峰；随观测记录可用格口、同时操作人数、实际取餐通道和异常。`pickup_channel` 可填 `cabinet`、`shelf`、`ground`、`window`、`other` 或 `unknown`。

时间戳使用同一时区的完整 ISO 8601 日期时间。正常柜取记录学生到达、开始验证、首次开门和取走关门。异常同样保留一行，`outcome` 填 `completed`、`abandoned` 或 `observation_ended`，`observation_end_time` 记录停止观察时刻。未看到的时点留空，未完成记录单独报告。入库仅提交空模板或经授权的匿名汇总。

| 现场计时区间 | 模型对照 |
| --- | --- |
| `student_arrival_time` → `pickup_start_time` | `student_queue_wait_min`，学生排队。 |
| `pickup_start_time` → `pickup_complete_time` | `pickup_service_min`，完成验证、开门、取走关门；正常柜取样本可形成 `pickup_service_samples_min`。 |
| `student_arrival_time` → `pickup_complete_time` | 柜前停留，等于 `student_queue_wait_min` 与 `pickup_service_min` 之和。 |
| `pickup_start_time` → `door_open_time` | 验证至开门，用于诊断扫码和开锁耗时。 |

计算时间差后换算为分钟。柜前模板只覆盖学生取餐侧。骑手到柜、入柜、通知及初始积压仍需结合[逐单观测模板](../data/templates/observations_template.csv)和授权的柜体记录。初始积压的剩余时长需要额外追踪开场已占格的餐品，单次可用格口快照只能确认占用数。按日期分开参数校准和留出验证，对照同一个柜体、通道和等待口径。
