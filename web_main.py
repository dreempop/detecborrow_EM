#!/usr/bin/env python3
"""
Web-only version for Docker/headless environments
Runs only the web server without GUI
"""

import cv2
import sqlite3
import numpy as np
from deepface import DeepFace
from datetime import datetime
import threading
import time

# Import custom modules
from device_detector import DeviceDetector
from person_detector import PersonDetector
from web_alert import web_server

# ========== Database Setup ==========
conn = sqlite3.connect('data/face_recognition.db', check_same_thread=False)
c = conn.cursor()

# สร้างตารางถ้ายังไม่มี
c.execute('''CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    embedding TEXT NOT NULL
)''')

c.execute('''CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_name TEXT NOT NULL
)''')

c.execute('''CREATE TABLE IF NOT EXISTS borrow_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    device_id INTEGER,
    borrow_time TEXT,
    return_time TEXT
)''')

c.execute('''CREATE TABLE IF NOT EXISTS attendance_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    time TEXT
)''')

conn.commit()

# ========== Initialize Detectors ==========
print("🔧 Initializing detectors...")
person_detector = PersonDetector()
device_detector = DeviceDetector()

print("🌐 Starting Web Alert Server...")
web_server.start()

print("✅ System initialized successfully!")
print("📡 Web interface available at http://localhost:5000")
print("💡 Access /alerts endpoint to view real-time alerts")
print("\nPress Ctrl+C to stop...")

# Keep the server running
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("\n⏹️  Shutting down...")
    print("👋 Goodbye!")
