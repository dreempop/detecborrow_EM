# Web Alert System
# ระบบแจ้งเตือนผ่านหน้าเว็บ

from flask import Flask, render_template, Response, jsonify
from flask_cors import CORS
import threading
import queue
import json
import base64
import cv2
from datetime import datetime

app = Flask(__name__)
CORS(app)

# Queue สำหรับเก็บการแจ้งเตือน
alert_queue = queue.Queue()
latest_alerts = []
max_alerts = 50

class WebAlertServer:
    def __init__(self, port=5000):
        self.port = port
        self.server_thread = None
        self.running = False
        
    def start(self):
        """เริ่ม web server"""
        if self.running:
            return
        
        self.running = True
        self.server_thread = threading.Thread(target=self._run_server, daemon=True)
        self.server_thread.start()
        
    def _run_server(self):
        """รัน Flask server"""
        app.run(host='0.0.0.0', port=self.port, debug=False, use_reloader=False)
    
    def send_alert(self, alert_type, message, image=None, person_name=None):
        """ส่งการแจ้งเตือน"""
        alert_data = {
            'type': alert_type,
            'message': message,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'person_name': person_name
        }
        
        # แปลงรูปภาพเป็น base64
        if image is not None:
            _, buffer = cv2.imencode('.jpg', image)
            image_base64 = base64.b64encode(buffer).decode('utf-8')
            alert_data['image'] = f'data:image/jpeg;base64,{image_base64}'
        
        # เพิ่มใน queue และ list
        alert_queue.put(alert_data)
        latest_alerts.insert(0, alert_data)
        
        # จำกัดจำนวนการแจ้งเตือน
        if len(latest_alerts) > max_alerts:
            latest_alerts.pop()
        
        return alert_data

# Instance
web_server = WebAlertServer()

# ========== Flask Routes ==========

@app.route('/')
def index():
    """หน้าแรก - Dashboard"""
    return render_template('index.html')

@app.route('/alerts')
def get_alerts():
    """ดึงรายการแจ้งเตือนทั้งหมด"""
    return jsonify(latest_alerts)

@app.route('/stream')
def stream():
    """Stream การแจ้งเตือนแบบ real-time (Server-Sent Events)"""
    def event_stream():
        while True:
            try:
                # รอการแจ้งเตือนใหม่
                alert = alert_queue.get(timeout=30)
                yield f"data: {json.dumps(alert)}\n\n"
            except queue.Empty:
                # ส่ง heartbeat
                yield f"data: {json.dumps({'type': 'heartbeat'})}\n\n"
    
    return Response(event_stream(), mimetype='text/event-stream')

@app.route('/clear')
def clear_alerts():
    """ล้างการแจ้งเตือนทั้งหมด"""
    latest_alerts.clear()
    return jsonify({'status': 'success'})

if __name__ == '__main__':
    web_server.start()
