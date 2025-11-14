from flask import Flask, request, send_from_directory, render_template_string
import os
import time
import cv2
import subprocess

app = Flask(__name__)

# ------------------- 绝对路径 -------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "videos")
THUMB_FOLDER = os.path.join(BASE_DIR, "thumbs")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(THUMB_FOLDER, exist_ok=True)


# ------------------- 工具：生成缩略图 -------------------

def generate_thumbnail(video_path, thumb_path):
    # 使用 ffmpeg 从 1 秒处截取一帧
    cmd = [
        "ffmpeg",
        "-y",              # 覆盖已有文件
        "-i", video_path,
        "-ss", "00:00:01",
        "-vframes", "1",
        thumb_path
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print("🖼 缩略图生成:", thumb_path)
    except Exception as e:
        print("⚠ 缩略图生成失败:", e)

# ------------------- 上传接口 -------------------
@app.route("/upload", methods=["POST"])
def upload_file():
    file = request.files["file"]

    save_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(save_path)
    print("📥 保存异常视频:", save_path)

    # 缩略图路径
    thumb_path = os.path.join(THUMB_FOLDER, file.filename.replace(".mp4", ".jpg"))
    generate_thumbnail(save_path, thumb_path)

    return "OK", 200


# ------------------- 视频访问 -------------------
@app.route("/video/<filename>")
def serve_video(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


# ------------------- 缩略图访问 -------------------
@app.route("/thumb/<filename>")
def serve_thumb(filename):
    return send_from_directory(THUMB_FOLDER, filename)


# ------------------- 事件列表页面（主界面） -------------------
@app.route("/events")
def list_events():
    files = sorted(os.listdir(UPLOAD_FOLDER), reverse=True)

    html = """
    <h1>📁 AI 异常事件记录</h1>
    <style>
        body { font-family: Arial; padding: 20px; }
        .item { display: flex; margin-bottom: 20px; }
        .thumb img { width: 200px; height: auto; border-radius: 4px; }
        .info { margin-left: 20px; }
        .timestamp { color: #666; }
        a { text-decoration: none; color: #0078ff; }
    </style>
    """

    for f in files:
        ts = f.replace("event_", "").replace(".mp4", "")
        ts = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(ts)))

        thumb_file = f.replace(".mp4", ".jpg")
        html += f"""
        <div class="item">
            <div class="thumb">
                <a href="/video/{f}" target="_blank">
                    <img src="/thumb/{thumb_file}">
                </a>
            </div>
            <div class="info">
                <a href="/video/{f}" target="_blank"><b>{f}</b></a><br>
                <span class="timestamp">时间：{ts}</span>
            </div>
        </div>
        """

    return html


if __name__ == "__main__":
    print("🔥 Flask 当前工作目录:", os.getcwd())
    app.run(port=5000, debug=True)