import sys
import os
import cv2
import yaml

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QLabel, QWidget, QVBoxLayout
)
from PyQt6.QtGui import (
    QImage, QPixmap, QPainter, QColor, QPen, QKeySequence, QShortcut
)
from PyQt6.QtCore import Qt, QTimer, QRect, pyqtSignal, QPoint

from detector import Detector
from recorder import Recorder
from uploader import upload
# ====== 配置加载（绝对路径） ======
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def load_config():
    config_path = os.path.join(BASE_DIR, "..", "config.yaml")
    print("加载配置文件:", config_path)
    return yaml.safe_load(open(config_path))


# ====== 专门用来画视频和选框的 QLabel ======
class VideoLabel(QLabel):
    roi_changed = pyqtSignal(tuple)        # (x1, y1, x2, y2)
    selecting_changed = pyqtSignal(bool)   # True / False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setScaledContents(False)

        self.select_mode = False   # 是否处于画框模式
        self.drawing = False       # 是否正在拖拽
        self.start_point = None
        self.preview_rect = None
        self.roi_rect = None       # 生效的 ROI

    def start_selection(self):
        """进入画框模式"""
        self.select_mode = True
        self.drawing = False
        self.preview_rect = None
        self.selecting_changed.emit(True)
        print("🖌 画框模式开启（Ctrl+3）：用鼠标左键拖拽一个区域")

    def mousePressEvent(self, event):
        if self.select_mode and event.button() == Qt.MouseButton.LeftButton:
            self.drawing = True
            self.start_point = event.position().toPoint()
            self.preview_rect = QRect(self.start_point, self.start_point)
            self.update()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.select_mode and self.drawing:
            current_point = event.position().toPoint()
            self.preview_rect = QRect(self.start_point, current_point).normalized()
            self.update()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.select_mode and self.drawing and event.button() == Qt.MouseButton.LeftButton:
            self.drawing = False
            end_point = event.position().toPoint()
            rect = QRect(self.start_point, end_point).normalized()

            MIN_SIZE = 40
            if rect.width() < MIN_SIZE or rect.height() < MIN_SIZE:
                print("⚠ 选区太小，忽略")
                self.preview_rect = None
                self.update()
            else:
                self.roi_rect = rect
                self.preview_rect = None
                self.select_mode = False
                self.selecting_changed.emit(False)

                print(f"✔ 选区确定: ({rect.left()}, {rect.top()}, {rect.right()}, {rect.bottom()})")
                self.roi_changed.emit(
                    (rect.left(), rect.top(), rect.right(), rect.bottom())
                )
                self.update()
        else:
            super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        # 先正常画出图像
        super().paintEvent(event)

        painter = QPainter(self)

        # 画一个整体轻微暗蒙版
        painter.setBrush(QColor(0, 0, 0, 80))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRect(self.rect())

        # 再画 ROI 高亮区域边框（仅边框，内部保持现有亮度）
        if self.roi_rect:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 0, 0), 2))
            painter.drawRect(self.roi_rect)

        # 正在拖拽时的预览框（绿色）
        if self.preview_rect and self.select_mode:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(0, 255, 0), 1))
            painter.drawRect(self.preview_rect)

        painter.end()


# ====== 主窗口 ======
class MainWindow(QMainWindow):
    def __init__(self, config):
        super().__init__()
        self.config = config

        self.setWindowTitle("Factory AI 监控 - PyQt6")
        self.cap = cv2.VideoCapture(config["camera_source"])

        ret, frame = self.cap.read()
        if not ret:
            raise RuntimeError("摄像头无法打开")

        h, w, _ = frame.shape

        # PyQt 界面布局
        self.video_label = VideoLabel()
        self.video_label.setFixedSize(w, h)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addWidget(self.video_label)
        self.setCentralWidget(central)

        # 信号连接
        self.video_label.roi_changed.connect(self.on_roi_changed)
        self.video_label.selecting_changed.connect(self.on_selecting_changed)

        # 默认 ROI（居中）
        x1, y1, x2, y2 = self.create_default_roi(w, h)
        self.current_roi = {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
        self.video_label.roi_rect = QRect(
            x1, y1,
            x2 - x1,
            y2 - y1
        )

        # 检测相关
        self.detector = Detector(self.config)
        self.recorder = Recorder(self.config["record_seconds"], self.config["save_folder"])
        self.is_selecting = False         # 当前是否在画框模式（为 True 时不做检测）
        self.frame = frame

        # 定时器刷新视频
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_frame)
        self.timer.start(33)  # ~30 FPS

        # Ctrl+3 启动画框模式
        self.shortcut_select = QShortcut(QKeySequence("Ctrl+3"), self)
        self.shortcut_select.activated.connect(self.start_selection)

        print("✅ PyQt6 监控界面已启动")
        print("   - Ctrl+3：画框（仅画框，不检测，超流畅）")
        print("   - ESC：关闭窗口")

    def create_default_roi(self, w, h):
        box_w = int(w * 0.3)
        box_h = int(h * 0.3)
        x1 = w // 2 - box_w // 2
        y1 = h // 2 - box_h // 2
        return x1, y1, x1 + box_w, y1 + box_h

    def start_selection(self):
        self.video_label.start_selection()

    def on_roi_changed(self, roi_tuple):
        x1, y1, x2, y2 = roi_tuple
        self.current_roi = {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
        print("🎯 当前监控区域更新为:", self.current_roi)

    def on_selecting_changed(self, flag: bool):
        self.is_selecting = flag
        if flag:
            print("🖌 进入画框状态，暂停检测")
        else:
            print("✅ 退出画框状态，恢复检测")

    def update_frame(self):
        ret, frame = self.cap.read()
        if not ret:
            return

        self.frame = frame

        # OpenCV 的 BGR → Qt 的 RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb_frame.shape
        bytes_per_line = ch * w
        qimg = QImage(
            rgb_frame.data,
            w,
            h,
            bytes_per_line,
            QImage.Format.Format_RGB888
        )
        self.video_label.setPixmap(QPixmap.fromImage(qimg))

        # 如果当前不在画框模式 → 执行检测
        if (not self.is_selecting) and self.current_roi is not None:
            anomaly, _ = self.detector.detect(frame, self.current_roi)
            if anomaly:
                print("🔥 检测到异常，开始录制并上传")
                video_path = self.recorder.record(self.cap)
                upload(video_path, self.config["upload_url"])

    def keyPressEvent(self, event):
        # ESC 退出
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self.cap.isOpened():
            self.cap.release()
        cv2.destroyAllWindows()
        event.accept()


def main():
    config = load_config()
    app = QApplication(sys.argv)
    win = MainWindow(config)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()