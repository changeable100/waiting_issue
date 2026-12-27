# 正式后端服务 API 契约与路由映射（v1）

维护人：王泽宇（`wzy/system-integration`）  
依赖核心：`locker_model/`（邹佩希主责，本服务仅通过公开 Python 接口调用，不修改模型内部语义）

## 一、旧演示路由与正式路由映射

| 旧演示路由（`web_server.py`） | 正式路由（`backend/app.py`） | 说明 |
| --- | --- | --- |
| `GET /api/scenarios` | `GET /api/v1/scenarios` | 返回可用场景列表、数据来源类型、默认容量与单场景参数版本哈希 |
| `POST /api/simulate` | `POST /api/v1/predictions` | 正式预测接口：返回多轮统计分布与版本元信息，不返回全量订单轨迹 |
| `POST /api/simulate` | `POST /api/v1/simulate` | 完整仿真接口：返回多轮预测、首轮 `trace` 及 12 段分时段爆仓预警与放地上风险 |
| 无 | `POST /api/v1/governance-sandbox` | 治堵决策沙盘：软催取提速 vs 硬扩容等效换算、A→B 邻柜分流与 4 情境抗压体检 |
| 无 | `GET /api/v1/optimization-schemes` | 读取优化模块（陈子吉）输出的候选配置 JSON；未交付前返回显式标记的占位样例 |
| 无 | `GET /api/v1/health` | 健康检查，返回模型版本、参数注册表版本与运行时长 |
| 无 | `GET /api/v1/system-status` | 返回缓存统计、计算治理限额、路由映射与五人联调状态 |

旧路由 `GET /api/scenarios` 与 `POST /api/simulate` 在 Flask 服务中保留兼容，同时原 `web_server.py` 与 `Start_Demo.cmd` 继续保持可独立运行。

## 二、核心接口规范

### 1. `POST /api/v1/predictions`

请求头：`Content-Type: application/json`

请求体示例：
```json
{
  "scenario_id": "weekday_clear_lunch_normal",
  "capacity": 16,
  "replications": 20,
  "seed": 42
}
```
* `scenario_id`：必填，精确匹配参数注册表中的场景 ID；缺失时返回 `422 SCENARIO_NOT_AVAILABLE`，绝不静默降级至晴天配置。
* `capacity`：可选（默认取场景配置值），整数 `1—200`。
* `replications`：可选（默认 `20`），整数 `1—100`。
* `seed`：可选（默认 `42`），整数 `0—2147483647`。

成功响应（`200 OK`）：原样保留 `locker_model.predict` 返回的 `schema_version`、`source_kind`、`provenance`、`metrics`、`run_mean_distribution`、`lockers`、`warnings`，并附加：
```json
{
  "settings": {
    "scenario_id": "weekday_clear_lunch_normal",
    "scenario_label": "工作日 · 晴天 · 午高峰 · 普通周",
    "capacity": 16,
    "replications": 20,
    "seed": 42
  },
  "meta": {
    "route": "/api/v1/predictions",
    "model_version": "locker-model-xxxxxxxxxx",
    "param_version": "param-xxxxxxxxxxxx",
    "cache_status": "MISS",
    "elapsed_ms": 48.2
  }
}
```
零订单空日场景下，`metrics` 中的均值与分位数返回 `null`、`count` 为 `0`，前端统一展示“无可用样本”，不得渲染为零等待。

## 三、计算治理与版本化缓存

1. **版本化 LRU 缓存**：缓存键绑定 `(route, model_version, param_version, scenario_id, capacity, replications, seed)`。后端实时监测注册表与参数 JSON 的文件签名并计算 SHA-256，一旦陆遥更新参数文件，旧缓存立即自然失效，绝不返回过期结果。
2. **规模限额**：请求体上限 `16 KB`；单配置最多 `10` 组柜体、`10000` 条轨迹订单；最大重复次数 `100`。
3. **超时与并发保护**：默认单次仿真超时 `15` 秒（超时返回 `504 COMPUTATION_TIMEOUT`），并发信号量上限 `2`（超限返回 `429 SERVICE_BUSY`）。
4. **参数目录热插拔**：通过环境变量 `LOCKER_REGISTRY_PATH` 可将参数目录由默认的 `examples/registry.json` 无缝切换为陆遥后续交付的 `data/parameters/registry.json`。

## 四、HTTP 错误码映射

| 状态码 | 错误码 `code` | 触发条件 |
| --- | --- | --- |
| `400` | `INVALID_MODEL_INPUT` | JSON 无效、字段缺失或参数越界 |
| `403` | `FORBIDDEN_ORIGIN` | 非本机/未授权 Origin 跨域请求 |
| `413` | `PAYLOAD_TOO_LARGE` | 请求体超过 16 KB |
| `415` | `UNSUPPORTED_MEDIA_TYPE` | 未使用 `application/json` |
| `422` | `SCENARIO_NOT_AVAILABLE` | 注册表中不存在该 `scenario_id` |
| `429` | `SERVICE_BUSY` | 并发计算配额已满 |
| `500` | `INTERNAL_ERROR` | 未预期内部异常（仅记日志，不暴露路径与堆栈） |
| `504` | `COMPUTATION_TIMEOUT` | 计算超过设定时限 |

## 五、调用示例

```powershell
# 启动正式 Flask 服务
.\.venv\Scripts\python.exe backend\app.py --open

# PowerShell 调用正式预测接口
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/api/v1/predictions `
  -ContentType "application/json" `
  -Body '{"scenario_id":"weekday_clear_lunch_normal","capacity":16,"replications":20,"seed":42}'
```
