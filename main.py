# Full MVP: Auto Face Recognition + Device Tracking System
# ระบบตรวจจับอุปกรณ์อัตโนมัติ - Raspberry Pi 5 Ready

# Install: pip install deepface opencv-python numpy tkinter pillow

import cv2
import sqlite3
import numpy as np
from deepface import DeepFace
import os

# Check if running in headless mode (e.g., Docker)
HEADLESS = os.environ.get('HEADLESS', 'false').lower() == 'true'

if not HEADLESS:
    import tkinter as tk
    from tkinter import ttk, messagebox, scrolledtext
    from PIL import Image, ImageTk

from datetime import datetime
import threading
import time

# Import custom detectors
from device_detector import DeviceDetector
from person_detector import PersonDetector
from web_alert import web_server

# ========== Face Engine ==========
def get_embedding(frame):
    try:
        result = DeepFace.represent(frame, model_name='Facenet', enforce_detection=False)
        if isinstance(result, list) and len(result) > 0:
            return np.array(result[0]['embedding'], dtype=np.float32)
        return None
    except:
        return None

def cosine_sim(a, b):
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))

# ========== Database Setup ==========
conn = sqlite3.connect('system.db')
c = conn.cursor()

c.execute('''CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    embedding BLOB
)''')

c.execute('''CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_name TEXT,
    status TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS borrow_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    device_id INTEGER,
    borrow_time TEXT,
    return_time TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    time TEXT
)''')

conn.commit()

# ========== Initialize Detectors ==========
person_detector = PersonDetector()
device_detector = DeviceDetector()

# เริ่ม Web Alert Server
web_server.start()

# ========== Global State ==========
monitoring_active = False
current_user = None
device_count_on_entry = 0
camera1_thread = None
camera2_thread = None
video_label1 = None  # Label สำหรับแสดงภาพกล้อง 1
video_label2 = None  # Label สำหรับแสดงภาพกล้อง 2

# ========== Core Recognition ==========
def recognize_user():
    cap = cv2.VideoCapture(0)
    ret, frame = cap.read()
    cap.release()

    if not ret:
        return None, None

    emb = get_embedding(frame)
    if emb is None:
        return None, None

    users = c.execute('SELECT id, name, embedding FROM users').fetchall()

    best_score = 0
    best_user = None

    for uid, name, blob in users:
        db_emb = np.frombuffer(blob, dtype=np.float32)
        score = cosine_sim(emb, db_emb)
        if score > best_score:
            best_score = score
            best_user = (uid, name)

    if best_score > 0.5:
        return best_user
    return None, None


# ========== Auto Monitoring System ==========
def update_video_frame(label, frame):
    """อัพเดทภาพในหน้า UI"""
    if label is None:
        return
    
    # ปรับขนาดภาพให้เหมาะกับ UI
    display_frame = cv2.resize(frame, (400, 300))
    # แปลง BGR เป็น RGB
    rgb_frame = cv2.cvtColor(display_frame, cv2.COLOR_BGR2RGB)
    # แปลงเป็น PIL Image
    img = Image.fromarray(rgb_frame)
    # แปลงเป็น PhotoImage
    imgtk = ImageTk.PhotoImage(image=img)
    
    # อัพเดท label
    label.imgtk = imgtk
    label.configure(image=imgtk)


def auto_monitoring_system():
    """ระบบตรวจสอบอัตโนมัติ - เฝ้าดูคนเข้า-ออกและอุปกรณ์"""
    global monitoring_active, current_user, device_count_on_entry
    
    cap1 = cv2.VideoCapture(0)  # กล้องตัวที่ 1 - สำหรับดูคน
    cap2 = cv2.VideoCapture(1)  # กล้องตัวที่ 2 - สำหรับดูแผงอุปกรณ์
    
    if not cap1.isOpened():
        update_status("ไม่สามารถเปิดกล้อง 1 ได้", "error")
        cap2.release()
        return
    
    if not cap2.isOpened():
        update_status("กล้อง 2 ไม่พร้อม - ใช้เฉพาะกล้อง 1", "error")
        cap2 = None
    
    update_status("เริ่มระบบตรวจสอบอัตโนมัติ...", "success")
    log_message("🟢 Web Alert: http://localhost:5000")
    
    while monitoring_active:
        # อ่านภาพจากกล้องตัวที่ 1
        ret1, frame1 = cap1.read()
        if not ret1:
            continue
        
        # ตรวจสอบการเข้า-ออกของคน
        event, has_person, boxes = person_detector.check_entry_exit(frame1)
        
        # แสดงผลกล้อง 1
        display_frame1 = person_detector.visualize_detection(frame1, boxes)
        
        # อัพเดทภาพใน UI
        root.after(0, lambda: update_video_frame(video_label1, display_frame1))
        
        # อ่านภาพจากกล้องตัวที่ 2 (ถ้ามี)
        frame2 = None
        if cap2 and cap2.isOpened():
            ret2, frame2 = cap2.read()
            if ret2:
                display_frame2, device_count = device_detector.visualize_devices(frame2)
                # อัพเดทภาพใน UI
                root.after(0, lambda: update_video_frame(video_label2, display_frame2))
        
        # จัดการเหตุการณ์
        if event == "ENTRY":
            handle_person_entry(frame1, frame2 if cap2 else None)
        
        elif event == "EXIT":
            handle_person_exit(frame1, frame2 if cap2 else None)
        
        time.sleep(0.1)  # ลด CPU usage
    
    # ปิดกล้อง
    cap1.release()
    if cap2:
        cap2.release()
    update_status("หยุดระบบตรวจสอบ", "info")


def handle_person_entry(person_frame, device_frame):
    """จัดการเมื่อคนเข้ามาในห้อง"""
    global current_user, device_count_on_entry
    
    update_status("🚪 ตรวจพบคนเข้าห้อง - กำลังจดจำใบหน้า...", "info")
    
    # จดจำใบหน้า
    emb = get_embedding(person_frame)
    if emb is None:
        update_status("ไม่สามารถจดจำใบหน้าได้", "error")
        current_user = None
        # ส่งแจ้งเตือนผ่านเว็บ
        web_server.send_alert(
            alert_type='warning',
            message='ตรวจพบคนเข้าห้อง แต่ไม่สามารถจดจำใบหน้าได้',
            image=person_frame
        )
        return
    
    # ค้นหาผู้ใช้
    users = c.execute('SELECT id, name, embedding FROM users').fetchall()
    best_score = 0
    best_user = None
    
    for uid, name, blob in users:
        db_emb = np.frombuffer(blob, dtype=np.float32)
        score = cosine_sim(emb, db_emb)
        if score > best_score:
            best_score = score
            best_user = (uid, name)
    
    if best_score > 0.5:
        current_user = best_user
        update_status(f"✅ จดจำผู้ใช้: {best_user[1]}", "success")
        
        # บันทึกเวลาเข้า
        c.execute('INSERT INTO attendance (user_id, time) VALUES (?, ?)', 
                 (best_user[0], datetime.now()))
        conn.commit()
        refresh_attendance_log()
        
        # ส่งแจ้งเตือนคนรู้จักผ่านเว็บ
        web_server.send_alert(
            alert_type='known',
            message=f'{best_user[1]} เข้าห้อง',
            image=person_frame,
            person_name=best_user[1]
        )
        
        # เช็คแผงอุปกรณ์ (กล้อง 2)
        if device_frame is not None:
            device_count_on_entry = device_detector.capture_reference(device_frame)
            update_status(f"📦 แผงมีอุปกรณ์: {device_count_on_entry} ชิ้น", "info")
            log_message(f"[เข้า] {best_user[1]} - อุปกรณ์: {device_count_on_entry} ชิ้น")
    else:
        update_status("❌ ไม่รู้จักบุคคลนี้", "error")
        current_user = None
        
        # ส่งแจ้งเตือนคนแปลกหน้าผ่านเว็บ ⚠️ สำคัญ!
        web_server.send_alert(
            alert_type='unknown',
            message='⚠️ ตรวจพบคนแปลกหน้าเข้าห้อง! ไม่มีข้อมูลในระบบ',
            image=person_frame,
            person_name='ไม่ทราบชื่อ'
        )
        log_message("⚠️ คนแปลกหน้าเข้าห้อง!")


def handle_person_exit(person_frame, device_frame):
    """จัดการเมื่อคนออกจากห้อง"""
    global current_user, device_count_on_entry
    
    if current_user is None:
        update_status("🚪 คนออกจากห้อง (ไม่รู้จัก)", "info")
        # ส่งแจ้งเตือน
        web_server.send_alert(
            alert_type='warning',
            message='คนแปลกหน้าออกจากห้อง',
            image=person_frame
        )
        return
    
    update_status(f"🚪 {current_user[1]} ออกจากห้อง - ตรวจสอบอุปกรณ์...", "info")
    
    # เช็คแผงอุปกรณ์อีกครั้ง
    if device_frame is not None:
        ref_count, current_count, difference = device_detector.detect_changes(device_frame)
        
        log_message(f"[ออก] {current_user[1]} - อุปกรณ์ตอนเข้า: {ref_count}, ตอนออก: {current_count}")
        
        if difference > 0:
            # มีอุปกรณ์หายไป = คนยืม
            update_status(f"🔴 {current_user[1]} ยืมอุปกรณ์ {difference} ชิ้น", "error")
            
            # ส่งแจ้งเตือนการยืมผ่านเว็บ
            web_server.send_alert(
                alert_type='warning',
                message=f'🔴 {current_user[1]} ยืมอุปกรณ์ {difference} ชิ้น',
                image=person_frame,
                person_name=current_user[1]
            )
            
            # บันทึกการยืม
            for i in range(difference):
                # สร้างรายการอุปกรณ์ชั่วคราว (หรือใช้ device ID จริง)
                device_name = f"อุปกรณ์-{datetime.now().strftime('%H%M%S')}-{i+1}"
                c.execute('INSERT INTO devices (device_name, status) VALUES (?, ?)',
                         (device_name, 'borrowed'))
                conn.commit()
                device_id = c.lastrowid
                
                c.execute('INSERT INTO borrow_logs (user_id, device_id, borrow_time) VALUES (?, ?, ?)',
                         (current_user[0], device_id, datetime.now()))
                conn.commit()
            
            log_message(f"✅ บันทึกการยืม {difference} ชิ้น สำเร็จ")
            refresh_device_list()
            
        elif difference < 0:
            # มีอุปกรณ์เพิ่มขึ้น = คนมาคืน
            returned_count = abs(difference)
            update_status(f"🟢 {current_user[1]} คืนอุปกรณ์ {returned_count} ชิ้น", "success")
            
            # ส่งแจ้งเตือนการคืนผ่านเว็บ
            web_server.send_alert(
                alert_type='known',
                message=f'🟢 {current_user[1]} คืนอุปกรณ์ {returned_count} ชิ้น',
                image=person_frame,
                person_name=current_user[1]
            )
            
            # หาอุปกรณ์ที่ยืมไว้
            borrowed = c.execute('''SELECT borrow_logs.id, devices.id, devices.device_name 
                FROM borrow_logs
                JOIN devices ON devices.id = borrow_logs.device_id
                WHERE borrow_logs.user_id=? AND return_time IS NULL
                LIMIT ?''', (current_user[0], returned_count)).fetchall()
            
            # บันทึกการคืน
            for log_id, device_id, device_name in borrowed:
                c.execute('UPDATE devices SET status="available" WHERE id=?', (device_id,))
                c.execute('UPDATE borrow_logs SET return_time=? WHERE id=?', 
                         (datetime.now(), log_id))
                conn.commit()
            
            log_message(f"✅ บันทึกการคืน {returned_count} ชิ้น สำเร็จ")
            refresh_device_list()
            
        else:
            # ไม่มีการเปลี่ยนแปลง
            update_status(f"✅ {current_user[1]} ไม่ได้ยืม/คืนอุปกรณ์", "success")
            log_message(f"[ออก] {current_user[1]} - ไม่มีการเปลี่ยนแปลงอุปกรณ์")
            
            # ส่งแจ้งเตือนออกจากห้องปกติ
            web_server.send_alert(
                alert_type='known',
                message=f'{current_user[1]} ออกจากห้อง',
                image=person_frame,
                person_name=current_user[1]
            )
    
    # รีเซ็ตสถานะ
    current_user = None
    device_count_on_entry = 0


def start_monitoring():
    """เริ่มระบบตรวจสอบอัตโนมัติ"""
    global monitoring_active, camera1_thread
    
    if monitoring_active:
        messagebox.showwarning("คำเตือน", "ระบบกำลังทำงานอยู่แล้ว")
        return
    
    monitoring_active = True
    camera1_thread = threading.Thread(target=auto_monitoring_system, daemon=True)
    camera1_thread.start()
    
    btn_start_monitor.config(state='disabled')
    btn_stop_monitor.config(state='normal')
    update_status("🟢 เริ่มระบบตรวจสอบอัตโนมัติ", "success")


def stop_monitoring():
    """หยุดระบบตรวจสอบอัตโนมัติ"""
    global monitoring_active
    
    monitoring_active = False
    btn_start_monitor.config(state='normal')
    btn_stop_monitor.config(state='disabled')
    update_status("🔴 หยุดระบบตรวจสอบ", "error")


def log_message(message):
    """เพิ่มข้อความใน log"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    system_log_text.insert(tk.END, f"[{timestamp}] {message}\n")
    system_log_text.see(tk.END)  # Scroll to bottom

# ========== UI Actions ==========
def enroll_user():
    name = entry_name.get()
    if name == '' or name == 'Enter name to enroll':
        messagebox.showerror('Error', 'กรุณากรอกชื่อก่อน')
        return

    update_status("กำลังเปิดกล้อง...", "info")
    cap = cv2.VideoCapture(0)
    ret, frame = cap.read()
    cap.release()

    if not ret:
        messagebox.showerror('Error', 'ไม่สามารถเปิดกล้องได้')
        return

    update_status("กำลังวิเคราะห์ใบหน้า...", "info")
    emb = get_embedding(frame)
    if emb is None:
        messagebox.showerror('Error', 'ไม่พบใบหน้า')
        update_status("ไม่พบใบหน้า", "error")
        return

    c.execute('INSERT INTO users (name, embedding) VALUES (?, ?)', (name, emb.tobytes()))
    conn.commit()
    messagebox.showinfo('สำเร็จ', f'ลงทะเบียนผู้ใช้: {name}')
    update_status(f"ลงทะเบียนสำเร็จ: {name}", "success")
    entry_name.delete(0, tk.END)
    refresh_user_list()


def mark_attendance():
    update_status("กำลังสแกนใบหน้า...", "info")
    uid, name = recognize_user()
    if uid is None:
        messagebox.showerror('Error', 'ไม่สามารถจดจำใบหน้าได้')
        update_status("จดจำใบหน้าไม่สำเร็จ", "error")
        return

    c.execute('INSERT INTO attendance (user_id, time) VALUES (?, ?)', (uid, datetime.now()))
    conn.commit()
    messagebox.showinfo('บันทึกเวลา', f'บันทึกเวลาเข้างาน: {name}')
    update_status(f"บันทึกเวลา: {name}", "success")
    refresh_attendance_log()


def borrow_device():
    update_status("กำลังสแกนใบหน้า...", "info")
    uid, name = recognize_user()
    if uid is None:
        messagebox.showerror('Error', 'ไม่สามารถจดจำใบหน้าได้')
        update_status("จดจำใบหน้าไม่สำเร็จ", "error")
        return

    devices = c.execute('SELECT id, device_name, status FROM devices').fetchall()

    if len(devices) == 0:
        messagebox.showinfo('Info', 'ไม่มีอุปกรณ์ในระบบ')
        return

    device_list = "\n".join([f"{d[0]}: {d[1]} ({d[2]})" for d in devices])
    device_id = simple_input('ยืมอุปกรณ์', device_list + '\nระบุ ID อุปกรณ์:')

    if device_id is None:
        return

    device = c.execute('SELECT status FROM devices WHERE id=?', (device_id,)).fetchone()
    if device is None:
        messagebox.showerror('Error', 'ไม่พบอุปกรณ์')
        return

    if device[0] == 'borrowed':
        messagebox.showerror('Error', 'อุปกรณ์ถูกยืมแล้ว')
        return

    c.execute('UPDATE devices SET status="borrowed" WHERE id=?', (device_id,))
    c.execute('INSERT INTO borrow_logs (user_id, device_id, borrow_time) VALUES (?, ?, ?)', (uid, device_id, datetime.now()))
    conn.commit()
    messagebox.showinfo('สำเร็จ', f'{name} ยืมอุปกรณ์แล้ว')
    update_status(f"{name} ยืมอุปกรณ์แล้ว", "success")
    refresh_device_list()


def return_device():
    update_status("กำลังสแกนใบหน้า...", "info")
    uid, name = recognize_user()
    if uid is None:
        messagebox.showerror('Error', 'ไม่สามารถจดจำใบหน้าได้')
        update_status("จดจำใบหน้าไม่สำเร็จ", "error")
        return

    borrowed = c.execute('''SELECT devices.id, devices.device_name FROM borrow_logs
        JOIN devices ON devices.id = borrow_logs.device_id
        WHERE borrow_logs.user_id=? AND return_time IS NULL''', (uid,)).fetchall()

    if len(borrowed) == 0:
        messagebox.showinfo('Info', 'ไม่มีอุปกรณ์ที่ยืม')
        return

    device_list = "\n".join([f"{d[0]}: {d[1]}" for d in borrowed])
    device_id = simple_input('คืนอุปกรณ์', device_list + '\nระบุ ID อุปกรณ์:')

    if device_id is None:
        return

    c.execute('UPDATE devices SET status="available" WHERE id=?', (device_id,))
    c.execute('UPDATE borrow_logs SET return_time=? WHERE device_id=? AND return_time IS NULL', (datetime.now(), device_id))
    conn.commit()
    messagebox.showinfo('สำเร็จ', f'{name} คืนอุปกรณ์แล้ว')
    update_status(f"{name} คืนอุปกรณ์แล้ว", "success")
    refresh_device_list()


def add_device():
    device_name = simple_input_text('เพิ่มอุปกรณ์', 'ชื่ออุปกรณ์:')
    if device_name:
        c.execute('INSERT INTO devices (device_name, status) VALUES (?, ?)', (device_name, 'available'))
        conn.commit()
        messagebox.showinfo('สำเร็จ', f'เพิ่มอุปกรณ์: {device_name}')
        update_status(f"เพิ่มอุปกรณ์: {device_name}", "success")
        refresh_device_list()


def refresh_user_list():
    users = c.execute('SELECT id, name FROM users').fetchall()
    user_list_text.delete(1.0, tk.END)
    user_list_text.insert(tk.END, "รายชื่อผู้ใช้:\n")
    user_list_text.insert(tk.END, "-" * 40 + "\n")
    for uid, name in users:
        user_list_text.insert(tk.END, f"ID: {uid} | ชื่อ: {name}\n")


def refresh_device_list():
    devices = c.execute('SELECT id, device_name, status FROM devices').fetchall()
    device_list_text.delete(1.0, tk.END)
    device_list_text.insert(tk.END, "รายการอุปกรณ์:\n")
    device_list_text.insert(tk.END, "-" * 40 + "\n")
    for did, name, status in devices:
        status_th = "พร้อมใช้" if status == "available" else "ถูกยืม"
        device_list_text.insert(tk.END, f"ID: {did} | {name} ({status_th})\n")


def refresh_attendance_log():
    logs = c.execute('''SELECT users.name, attendance.time FROM attendance
        JOIN users ON users.id = attendance.user_id
        ORDER BY attendance.time DESC LIMIT 10''').fetchall()
    attendance_log_text.delete(1.0, tk.END)
    attendance_log_text.insert(tk.END, "บันทึกเวลา (10 รายการล่าสุด):\n")
    attendance_log_text.insert(tk.END, "-" * 40 + "\n")
    for name, time in logs:
        attendance_log_text.insert(tk.END, f"{name} - {time}\n")


def update_status(message, status_type="info"):
    status_label.config(text=message)
    if status_type == "success":
        status_label.config(fg="#2ecc71")
    elif status_type == "error":
        status_label.config(fg="#e74c3c")
    else:
        status_label.config(fg="#3498db")


# ========== Helper Input ==========
def simple_input(title, prompt):
    popup = tk.Toplevel(root)
    popup.title(title)
    popup.geometry('350x250')
    popup.configure(bg='#ecf0f1')

    label = tk.Label(popup, text=prompt, bg='#ecf0f1', font=('Arial', 10))
    label.pack(pady=15)

    entry = tk.Entry(popup, font=('Arial', 12), width=20)
    entry.pack(pady=10)

    result = {'value': None}

    def submit():
        result['value'] = entry.get()
        popup.destroy()

    tk.Button(popup, text='ตกลง', command=submit, bg='#3498db', fg='white', 
              font=('Arial', 10, 'bold'), padx=20, pady=5).pack(pady=10)
    
    root.wait_window(popup)

    try:
        return int(result['value'])
    except:
        return None


def simple_input_text(title, prompt):
    popup = tk.Toplevel(root)
    popup.title(title)
    popup.geometry('350x200')
    popup.configure(bg='#ecf0f1')

    label = tk.Label(popup, text=prompt, bg='#ecf0f1', font=('Arial', 10))
    label.pack(pady=15)

    entry = tk.Entry(popup, font=('Arial', 12), width=25)
    entry.pack(pady=10)

    result = {'value': None}

    def submit():
        result['value'] = entry.get()
        popup.destroy()

    tk.Button(popup, text='ตกลง', command=submit, bg='#3498db', fg='white', 
              font=('Arial', 10, 'bold'), padx=20, pady=5).pack(pady=10)
    
    root.wait_window(popup)

    return result['value']

# ========== UI ==========
if not HEADLESS:
    root = tk.Tk()
    root.title('ระบบตรวจจับอุปกรณ์อัตโนมัติ - Auto Device Tracking System')
    root.geometry('1200x800')
    root.configure(bg='#2c3e50')

# สไตล์
title_font = ('Arial', 20, 'bold')
subtitle_font = ('Arial', 14, 'bold')
button_font = ('Arial', 11, 'bold')
text_font = ('Arial', 10)

# Header
header_frame = tk.Frame(root, bg='#34495e', height=80)
header_frame.pack(fill='x')

title_label = tk.Label(header_frame, text='🤖 ระบบตรวจจับอุปกรณ์อัตโนมัติ', 
                       font=title_font, bg='#34495e', fg='white')
title_label.pack(pady=10)

subtitle_label = tk.Label(header_frame, text='Auto Device Tracking with Face Recognition', 
                         font=('Arial', 10), bg='#34495e', fg='#ecf0f1')
subtitle_label.pack()

# Main Container
main_container = tk.Frame(root, bg='#2c3e50')
main_container.pack(fill='both', expand=True, padx=20, pady=10)

# ========== Left Panel - Auto Monitoring ==========
left_panel = tk.Frame(main_container, bg='#ecf0f1', width=450)
left_panel.pack(side='left', fill='both', padx=(0, 10), pady=10)

# Video Display Section
video_frame = tk.LabelFrame(left_panel, text=' 📹 Live Camera Feed ', 
                           font=subtitle_font, bg='#ecf0f1', fg='#2c3e50')
video_frame.pack(fill='x', padx=15, pady=10)

# กล้อง 1
tk.Label(video_frame, text='กล้อง 1: ตรวจจับคน', 
         font=text_font, bg='#ecf0f1', fg='#16a085').pack(anchor='w', padx=10, pady=(10,5))
video_label1 = tk.Label(video_frame, bg='#2c3e50', width=400, height=200)
video_label1.pack(padx=10, pady=(0,10))

# กล้อง 2
tk.Label(video_frame, text='กล้อง 2: แผงอุปกรณ์', 
         font=text_font, bg='#ecf0f1', fg='#16a085').pack(anchor='w', padx=10, pady=(10,5))
video_label2 = tk.Label(video_frame, bg='#2c3e50', width=400, height=200)
video_label2.pack(padx=10, pady=(0,10))

# Auto Monitor Section
monitor_frame = tk.LabelFrame(left_panel, text=' 🎥 ระบบตรวจสอบอัตโนมัติ ', 
                              font=subtitle_font, bg='#ecf0f1', fg='#2c3e50')
monitor_frame.pack(fill='x', padx=15, pady=10)

tk.Label(monitor_frame, text='กล้อง 1: ตรวจจับคนเข้า-ออก', 
         font=text_font, bg='#ecf0f1', fg='#16a085').pack(anchor='w', padx=10, pady=(10,0))
tk.Label(monitor_frame, text='กล้อง 2: ตรวจจับอุปกรณ์บนแผง', 
         font=text_font, bg='#ecf0f1', fg='#16a085').pack(anchor='w', padx=10, pady=(0,10))

btn_start_monitor = tk.Button(monitor_frame, text='▶️ เริ่มระบบ', 
                              command=start_monitoring, bg='#27ae60', fg='white', 
                              font=button_font, padx=30, pady=10, width=15)
btn_start_monitor.pack(pady=(5,5))

btn_stop_monitor = tk.Button(monitor_frame, text='⏸️ หยุดระบบ', 
                             command=stop_monitoring, bg='#e74c3c', fg='white', 
                             font=button_font, padx=30, pady=10, width=15, state='disabled')
btn_stop_monitor.pack(pady=(5,15))

tk.Label(monitor_frame, text='🌐 Web Alert: http://localhost:5000', 
         font=('Arial', 9, 'italic'), bg='#ecf0f1', fg='#3498db').pack(pady=(0,10))

# System Log Section
log_frame = tk.LabelFrame(left_panel, text=' 📋 บันทึกระบบ (System Log) ', 
                         font=subtitle_font, bg='#ecf0f1', fg='#2c3e50')
log_frame.pack(fill='both', expand=True, padx=15, pady=10)

system_log_text = scrolledtext.ScrolledText(log_frame, font=('Courier', 9), 
                                            wrap=tk.WORD, height=15, bg='#2c3e50', 
                                            fg='#2ecc71')
system_log_text.pack(fill='both', expand=True, padx=10, pady=10)

# Enroll Section (Manual)
enroll_frame = tk.LabelFrame(left_panel, text=' 📝 ลงทะเบียนผู้ใช้ (Manual) ', 
                             font=subtitle_font, bg='#ecf0f1', fg='#2c3e50')
enroll_frame.pack(fill='x', padx=15, pady=10)

tk.Label(enroll_frame, text='ชื่อผู้ใช้:', font=text_font, bg='#ecf0f1').pack(anchor='w', padx=10, pady=(10,0))
entry_name = tk.Entry(enroll_frame, font=('Arial', 12), width=30)
entry_name.pack(padx=10, pady=(5,10))

btn_enroll = tk.Button(enroll_frame, text='ลงทะเบียน', command=enroll_user, 
                       bg='#3498db', fg='white', font=button_font, padx=20, pady=8)
btn_enroll.pack(pady=(0,15))

# Status Bar in Left Panel
status_frame = tk.Frame(left_panel, bg='#34495e', height=50)
status_frame.pack(fill='x', side='bottom')

status_label = tk.Label(status_frame, text='พร้อมใช้งาน', 
                       font=('Arial', 10), bg='#34495e', fg='#2ecc71')
status_label.pack(pady=10)

# ========== Right Panel - Information Display ==========
right_panel = tk.Frame(main_container, bg='#ecf0f1')
right_panel.pack(side='right', fill='both', expand=True, pady=10)

# Tab Control
notebook = ttk.Notebook(right_panel)
notebook.pack(fill='both', expand=True, padx=10, pady=10)

# Tab 1: User List
user_tab = tk.Frame(notebook, bg='white')
notebook.add(user_tab, text='👥 รายชื่อผู้ใช้')

user_list_text = scrolledtext.ScrolledText(user_tab, font=text_font, 
                                           wrap=tk.WORD, height=20)
user_list_text.pack(fill='both', expand=True, padx=10, pady=10)

btn_refresh_users = tk.Button(user_tab, text='🔄 รีเฟรช', command=refresh_user_list, 
                              bg='#3498db', fg='white', font=button_font, padx=15, pady=5)
btn_refresh_users.pack(pady=(0,10))

# Tab 2: Device List
device_tab = tk.Frame(notebook, bg='white')
notebook.add(device_tab, text='📦 รายการอุปกรณ์')

device_list_text = scrolledtext.ScrolledText(device_tab, font=text_font, 
                                            wrap=tk.WORD, height=20)
device_list_text.pack(fill='both', expand=True, padx=10, pady=10)

device_button_frame = tk.Frame(device_tab, bg='white')
device_button_frame.pack(pady=(0,10))

btn_refresh_devices = tk.Button(device_button_frame, text='🔄 รีเฟรช', 
                                command=refresh_device_list, 
                                bg='#3498db', fg='white', font=button_font, padx=15, pady=5)
btn_refresh_devices.pack(side='left', padx=5)

btn_add_device = tk.Button(device_button_frame, text='+ เพิ่มอุปกรณ์', 
                          command=add_device, 
                          bg='#9b59b6', fg='white', font=button_font, padx=15, pady=5)
btn_add_device.pack(side='left', padx=5)

# Tab 3: Attendance Log
attendance_tab = tk.Frame(notebook, bg='white')
notebook.add(attendance_tab, text='⏰ บันทึกเวลา')

attendance_log_text = scrolledtext.ScrolledText(attendance_tab, font=text_font, 
                                               wrap=tk.WORD, height=20)
attendance_log_text.pack(fill='both', expand=True, padx=10, pady=10)

btn_refresh_attendance = tk.Button(attendance_tab, text='🔄 รีเฟรช', 
                                   command=refresh_attendance_log, 
                                   bg='#3498db', fg='white', font=button_font, padx=15, pady=5)
btn_refresh_attendance.pack(pady=(0,10))

# Tab 4: Borrow History
history_tab = tk.Frame(notebook, bg='white')
notebook.add(history_tab, text='📊 ประวัติการยืม')

history_text = scrolledtext.ScrolledText(history_tab, font=text_font, 
                                        wrap=tk.WORD, height=20)
history_text.pack(fill='both', expand=True, padx=10, pady=10)

def refresh_borrow_history():
    logs = c.execute('''SELECT users.name, devices.device_name, 
        borrow_logs.borrow_time, borrow_logs.return_time 
        FROM borrow_logs
        JOIN users ON users.id = borrow_logs.user_id
        JOIN devices ON devices.id = borrow_logs.device_id
        ORDER BY borrow_logs.borrow_time DESC LIMIT 20''').fetchall()
    
    history_text.delete(1.0, tk.END)
    history_text.insert(tk.END, "ประวัติการยืม-คืน (20 รายการล่าสุด):\n")
    history_text.insert(tk.END, "=" * 60 + "\n")
    
    for name, device, borrow_time, return_time in logs:
        status = "✅ คืนแล้ว" if return_time else "🔴 ยังไม่คืน"
        history_text.insert(tk.END, f"\nผู้ใช้: {name}\n")
        history_text.insert(tk.END, f"อุปกรณ์: {device}\n")
        history_text.insert(tk.END, f"ยืม: {borrow_time}\n")
        history_text.insert(tk.END, f"คืน: {return_time if return_time else status}\n")
        history_text.insert(tk.END, "-" * 60 + "\n")

btn_refresh_history = tk.Button(history_tab, text='🔄 รีเฟรช', 
                                command=refresh_borrow_history, 
                                bg='#3498db', fg='white', font=button_font, padx=15, pady=5)
btn_refresh_history.pack(pady=(0,10))

# Initialize data display
if not HEADLESS:
    refresh_user_list()
    refresh_device_list()
    refresh_attendance_log()
    refresh_borrow_history()
    log_message("ระบบพร้อมใช้งาน - กด 'เริ่มระบบ' เพื่อเริ่มการตรวจสอบอัตโนมัติ")
    root.mainloop()
else:
    # Headless mode - run web server only
    print("🚀 Running in headless mode - Web server only")
    print("📡 Web interface available at http://localhost:5000")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n⏹️  Shutting down...")
