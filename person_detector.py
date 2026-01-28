# Person Detection System
# ระบบตรวจจับคนเข้า-ออก

import cv2
import numpy as np
from datetime import datetime, timedelta

class PersonDetector:
    """ตรวจจับคนเข้า-ออกห้อง"""
    
    def __init__(self):
        # ใช้ HOG descriptor สำหรับตรวจจับคน
        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        
        # ใช้ background subtraction
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2()
        
        # ติดตามสถานะ
        self.person_present = False
        self.last_detection_time = None
        self.detection_threshold = 2  # วินาที
        
    def detect_person(self, frame):
        """ตรวจจับว่ามีคนในเฟรมหรือไม่"""
        # ลดขนาดภาพเพื่อเพิ่มความเร็ว
        small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
        
        # ตรวจจับคนด้วย HOG
        boxes, weights = self.hog.detectMultiScale(small_frame, 
                                                    winStride=(8, 8),
                                                    padding=(4, 4),
                                                    scale=1.05)
        
        has_person = len(boxes) > 0
        
        return has_person, boxes, weights
    
    def detect_motion(self, frame):
        """ตรวจจับการเคลื่อนไหว"""
        fg_mask = self.bg_subtractor.apply(frame)
        
        # นับพิกเซลที่มีการเคลื่อนไหว
        motion_pixels = cv2.countNonZero(fg_mask)
        frame_area = frame.shape[0] * frame.shape[1]
        motion_percentage = (motion_pixels / frame_area) * 100
        
        return motion_percentage > 0.5  # มีการเคลื่อนไหวมากกว่า 0.5%
    
    def check_entry_exit(self, frame):
        """ตรวจสอบว่าคนเข้าหรือออกจากห้อง"""
        has_person, boxes, _ = self.detect_person(frame)
        current_time = datetime.now()
        
        event = None
        
        if has_person and not self.person_present:
            # คนเข้ามาในห้อง
            self.person_present = True
            self.last_detection_time = current_time
            event = "ENTRY"
            
        elif not has_person and self.person_present:
            # ตรวจสอบว่าคนหายไปจริงหรือไม่ (รอสักครู่)
            if self.last_detection_time:
                time_diff = (current_time - self.last_detection_time).total_seconds()
                if time_diff > self.detection_threshold:
                    # คนออกจากห้องแล้ว
                    self.person_present = False
                    event = "EXIT"
        
        elif has_person and self.person_present:
            # อัพเดทเวลาที่เจอคนล่าสุด
            self.last_detection_time = current_time
        
        return event, has_person, boxes
    
    def visualize_detection(self, frame, boxes):
        """วาดกรอบคนที่ตรวจจับได้"""
        result = frame.copy()
        
        for (x, y, w, h) in boxes:
            # ขยายกรอบกลับเป็นขนาดเดิม (เพราะเราลดขนาดไว้)
            x, y, w, h = x*2, y*2, w*2, h*2
            cv2.rectangle(result, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(result, "Person", (x, y-10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
        
        # แสดงสถานะ
        status = "Person Present" if self.person_present else "No Person"
        color = (0, 255, 0) if self.person_present else (0, 0, 255)
        cv2.putText(result, status, (10, 30),
                   cv2.FONT_HERSHEY_SIMPLEX, 1, color, 2)
        
        return result
