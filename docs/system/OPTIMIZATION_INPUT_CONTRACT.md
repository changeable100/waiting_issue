# 优化结果展示对接契约（系统层 ← 优化模块）

维护人：王泽宇（接收展示方）  
对接方：陈子吉（`czj/optimization` 优化模块主责）

## 一、职责边界

* 优化模块负责生成候选配置、执行搜索、校验成本约束与产出可复现实验结果；
* 系统层（`backend/` 与 `web/`、`miniprogram/`）**不自行编写优化搜索算法，也不在前端推断优化结论**，仅按本契约读取 JSON 文件并忠实展示方案 ID、版本、指标、约束及来源标签。

## 二、约定交付路径与自动切换机制

* 正式交付路径：`results/optimization/schemes.json`（或通过环境变量 `LOCKER_OPT_SCHEMES_PATH` 指定）。
* 当正式文件存在时，`GET /api/v1/optimization-schemes` 自动加载正式文件并计算 `file_version`（SHA-256 摘要）；
* 正式文件尚未交付前，系统自动回退至 `backend/fixtures/optimization_contract_sample.json`，并在响应中强制标记 `"is_placeholder": true`，前端同步弹出“接口联调占位样例，不作为优化结论”提示。

## 三、JSON 字段要求（schema_version 1.0）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `schema_version` | string | 固定 `"1.0"` |
| `delivery_status` | string | `"formal"` 或 `"contract_placeholder"` |
| `is_placeholder` | boolean | 正式交付设为 `false` |
| `source_kind` | string | `synthetic` / `observed` / `literature` / `mixed` |
| `provenance` | string | 参数版本、随机种子、重复次数与来源说明 |
| `scenario_id` / `scenario_label` | string | 对应情境标识与中文名 |
| `baseline_scheme_id` | string | 对照基线方案 ID |
| `objective_definition` | string | 明确优化的是投递等待、学生排队还是总延迟 |
| `schemes` | array | 至少包含 3 组候选方案（含基线），每项含 `scheme_id`、`scheme_name`、`config`、`metrics`、`cost_note`、`vs_baseline` |
| `limitations` | array[string] | 明确适用条件、未建模因素与局限 |
