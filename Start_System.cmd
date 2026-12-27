@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ==================================================
echo   校园外卖柜 · 正式后端与小程序本地联调一键启动
echo ==================================================

if exist ".venv\Scripts\python.exe" goto run_app

echo [1/2] 首次运行：正在自动创建虚拟环境并安装依赖（simpy, flask）...
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10 及以上版本并勾选 Add Python to PATH。
    pause
    exit /b 1
)

python -m venv .venv
if errorlevel 1 (
    echo [错误] 创建虚拟环境 .venv 失败，请检查 Python 安装环境。
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [错误] 依赖安装失败，请检查网络连接后重试，或手动执行：
    echo        .venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

:run_app
echo [2/2] 正在启动 Flask 正式后端（http://127.0.0.1:8765）...
echo       - Web 工作台：      http://127.0.0.1:8765/
echo       - 小程序 1:1 预览： http://127.0.0.1:8765/mobile
echo       - 微信开发者工具：导入本目录 miniprogram 文件夹（测试号 + 勾选不校验合法域名）
echo       （演示期间请保持本窗口打开，按 Ctrl+C 可停止服务）
echo.
".venv\Scripts\python.exe" backend\app.py --open
pause
