# Device Detection System
# ระบบตรวจจับอุปกรณ์บนแผง

import cv2
import numpy as np

class DeviceDetector:
    """ตรวจจับอุปกรณ์บนแผงโดยใช้ object detection"""
    
    def __init__(self):
        # ใช้ background subtraction สำหรับตรวจจับการเปลี่ยนแปลง
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, 
            varThreshold=16, 
            detectShadows=True
        )
        self.reference_frame = None
        self.min_contour_area = 500  # ขนาดต่ำสุดของอุปกรณ์
        
    def capture_reference(self, frame):
        """เก็บภาพอ้างอิงของแผงอุปกรณ์"""
        self.reference_frame = frame.copy()
        # Reset background subtractor
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=500, 
            varThreshold=16, 
            detectShadows=True
        )
        return self.count_devices(frame)
    
    def count_devices(self, frame):
        """นับจำนวนอุปกรณ์บนแผง"""
        # แปลงเป็น grayscale
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        # ใช้ blur เพื่อลด noise
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        
        # ใช้ threshold
        _, thresh = cv2.threshold(blurred, 60, 255, cv2.THRESH_BINARY_INV)
        
        # หา contours
        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, 
                                       cv2.CHAIN_APPROX_SIMPLE)
        
        # กรองเฉพาะ contours ที่มีขนาดเหมาะสม
        valid_contours = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > self.min_contour_area:
                valid_contours.append(cnt)
        
        return len(valid_contours), valid_contours
    
    def detect_changes(self, current_frame):
        """ตรวจจับการเปลี่ยนแปลงอุปกรณ์"""
        if self.reference_frame is None:
            return 0, 0, []
        
        # นับอุปกรณ์ในภาพอ้างอิง
        ref_count, _ = self.count_devices(self.reference_frame)
        
        # นับอุปกรณ์ในภาพปัจจุบัน
        current_count, contours = self.count_devices(current_frame)
        
        # คำนวณความแตกต่าง
        difference = ref_count - current_count
        
        return ref_count, current_count, difference
    
    def get_device_positions(self, frame):
        """ดึงตำแหน่งของอุปกรณ์ทั้งหมด"""
        _, contours = self.count_devices(frame)
        positions = []
        
        for cnt in contours:
            M = cv2.moments(cnt)
            if M["m00"] != 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                positions.append((cx, cy))
        
        return positions
    
    def visualize_devices(self, frame):
        """วาดกรอบอุปกรณ์บนภาพ"""
        result = frame.copy()
        count, contours = self.count_devices(frame)
        
        for i, cnt in enumerate(contours):
            # วาดกรอบรอบอุปกรณ์
            x, y, w, h = cv2.boundingRect(cnt)
            cv2.rectangle(result, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(result, f"Device {i+1}", (x, y-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        
        # แสดงจำนวนทั้งหมด
        cv2.putText(result, f"Total: {count} devices", (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)
        
        return result, count
