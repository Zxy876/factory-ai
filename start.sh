#!/bin/bash

# 进入项目根目录
cd "$(dirname "$0")"

# 激活虚拟环境
source venv/bin/activate

# 打印提示
echo "======================================"
echo "🚀 启动 Flask 服务器 (server/app.py)"
echo "🚀 启动 AI 检测程序 (ai_core/run.py)"
echo "======================================"

# 启动 Flask（后台）
python server/app.py &
FLASK_PID=$!

# 等 1 秒让服务器先启动
sleep 1

# 启动 AI 程序（前台）
python ai_core/run.py

# 当 run.py 退出时，自动停止 Flask
echo "🛑 终止 Flask (PID=$FLASK_PID)"
kill $FLASK_PID
