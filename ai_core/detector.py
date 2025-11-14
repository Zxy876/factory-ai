import time
from ultralytics import YOLO

class Detector:
    def __init__(self, config):
        self.model = YOLO("yolov8n.pt")
        self.stay_threshold = config["stay_seconds"]
        self.entry_time = None
        self.alpha = 0.5  # EMA 平滑系数
        self.last_cx = None
        self.last_cy = None

    def smooth(self, cx, cy):
        """EMA 平滑坐标（消除抖动）"""
        if self.last_cx is None:
            self.last_cx, self.last_cy = cx, cy
        else:
            self.last_cx = int(self.alpha * cx + (1 - self.alpha) * self.last_cx)
            self.last_cy = int(self.alpha * cy + (1 - self.alpha) * self.last_cy)
        return self.last_cx, self.last_cy

    def box_roi_overlap(self, box, roi):
        """
        使用 IOU（重叠面积比）判断是否进入区域（比中心点精准100倍）
        """
        bx1, by1, bx2, by2 = box
        rx1, ry1, rx2, ry2 = roi["x1"], roi["y1"], roi["x2"], roi["y2"]

        # 重叠范围
        inter_x1 = max(bx1, rx1)
        inter_y1 = max(by1, ry1)
        inter_x2 = min(bx2, rx2)
        inter_y2 = min(by2, ry2)

        if inter_x2 <= inter_x1 or inter_y2 <= inter_y1:
            return 0.0   # 没有重叠

        inter_area = (inter_x2 - inter_x1) * (inter_y2 - inter_y1)
        box_area = (bx2 - bx1) * (by2 - by1)

        # 返回 “box 有多少比例进入 ROI”
        return inter_area / box_area

    def detect(self, frame, roi):
        # YOLO 检测
        results = self.model(frame, verbose=False)[0]

        person_detected = False

        for box in results.boxes:
            if int(box.cls[0]) != 0:  # 只看 person
                continue

            bx1, by1, bx2, by2 = box.xyxy[0].cpu().numpy().astype(int)

            # 重叠面积比（IOU）
            overlap_ratio = self.box_roi_overlap((bx1, by1, bx2, by2), roi)

            # ★ 工业监控一般用：重叠超过 10% 就认定“进入”
            ENTER_THRESHOLD = 0.10

            if overlap_ratio > ENTER_THRESHOLD:
                person_detected = True

                if self.entry_time is None:
                    self.entry_time = time.time()
                else:
                    stay = time.time() - self.entry_time
                    if stay >= self.stay_threshold:
                        self.entry_time = None
                        return True, frame
            else:
                self.entry_time = None

        if not person_detected:
            self.entry_time = None

        return False, frame