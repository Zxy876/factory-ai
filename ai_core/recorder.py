import cv2
import time
import subprocess
import os

class Recorder:
    def __init__(self, record_seconds, save_folder):
        self.record_seconds = record_seconds
        self.save_folder = os.path.abspath(save_folder)

        os.makedirs(self.save_folder, exist_ok=True)

    def record(self, cap):
        timestamp = int(time.time())
        raw_path = os.path.join(self.save_folder, f"raw_{timestamp}.avi")
        final_path = os.path.join(self.save_folder, f"event_{timestamp}.mp4")

        # ----------- 录制 AVI（OpenCV 最稳定格式）-----------
        fourcc = cv2.VideoWriter_fourcc(*"XVID")
        fps = 20

        ret, frame = cap.read()
        if not ret:
            print("❌ 无法从摄像头读取画面，录制中断")
            return None

        h, w, _ = frame.shape
        writer = cv2.VideoWriter(raw_path, fourcc, fps, (w, h))

        print("🎥 正在录制 AVI 原始视频:", raw_path)

        start = time.time()
        while time.time() - start < self.record_seconds:
            ret, frame = cap.read()
            if not ret:
                break
            writer.write(frame)

        writer.release()

        # ----------- 转码成浏览器支持的 MP4 (H.264 + AAC) -----------
        print("🎬 正在转码为浏览器兼容 MP4 ...")

        cmd = [
            "ffmpeg",
            "-y",                # 覆盖已有文件
            "-i", raw_path,      # 输入原始 AVI
            "-vcodec", "libx264",  
            "-pix_fmt", "yuv420p",
            "-acodec", "aac",
            final_path
        ]

        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        print("📦 转码完成:", final_path)

        # 删除原始 AVI
        os.remove(raw_path)

        return final_path