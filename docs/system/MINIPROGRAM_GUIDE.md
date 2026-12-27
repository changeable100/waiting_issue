# 微信小程序本地导入与联调指南

维护人：王泽宇（`wzy/system-integration`）

## 一、前提条件

1. 已安装 **微信开发者工具（稳定版）** 并使用个人微信扫码登录；
2. 已在本仓库启动正式 Flask 后端服务：
   * 双击根目录 `Start_System.cmd`，或在终端运行：
     ```powershell
     .\.venv\Scripts\python.exe backend\app.py
     ```
   * 看到终端输出 `Campus Locker Formal Backend (Flask v1): http://127.0.0.1:8765` 即表示服务就绪。

## 二、3 步导入微信开发者工具

1. 打开微信开发者工具，选择 **「小程序」→「导入」**；
2. **项目目录**选择本仓库下的 `miniprogram` 文件夹（包含 `project.config.json` 与 `app.json`）；
3. **AppID** 一栏直接点击 **「测试号」**（免费、无需审核），点击「导入」。

## 三、开启本地 HTTP 联调

1. 导入完成后，点击右上角 **「详情」→「本地设置」**；
2. 勾选 **「不校验合法域名、web-view（业务域名）、TLS 版本以及 HTTPS 证书」**；
3. 点击顶部「编译」，模拟器即自动向 `http://127.0.0.1:8765/api/v1/predictions` 发起真实请求。

## 四、页面功能说明

* **等待预测（`pages/index`）**：支持 16 情境组合、快捷预设、格口数/重复次数/随机种子设定；实时展示投递等待、学生取餐排队、总延迟、P50/P90/P95 经验分位数、缓存状态（HIT/MISS）与耗时，并保留 `synthetic` 警示与 `null` 空样本保护。
* **配置方案（`pages/schemes`）**：对接 `GET /api/v1/optimization-schemes`，展示候选配置对比表与占位/实证标识。
* **服务状态（`pages/status`）**：对接 `GET /api/v1/system-status`，查看模型版本、参数注册表版本、缓存命中率，并支持修改后端 URL（如填入本机局域网 IP 供同一 Wi-Fi 下真机预览）。

## 五、免安装备用展示方式

如汇报电脑未安装微信开发者工具，可直接访问 `http://127.0.0.1:8765/mobile`（或在 Web 工作台点击 **「03 小程序手机预览」** 标签页），即可在浏览器内进行 1:1 移动端交互演示。
