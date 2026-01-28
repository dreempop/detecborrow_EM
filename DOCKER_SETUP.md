# 🐳 Docker Setup Guide

คู่มือการใช้งาน Docker สำหรับระบบตรวจจับใบหน้าอัตโนมัติ

---

## 📋 ข้อกำหนด

### Windows
- Docker Desktop for Windows
- WSL2 enabled
- กล้อง USB

### Linux
- Docker Engine
- Docker Compose
- สิทธิ์ในการเข้าถึงกล้อง (`/dev/video0`, `/dev/video1`)

### Raspberry Pi
- Docker Engine (ติดตั้งผ่าน convenience script)
- กล้อง CSI หรือ USB

---

## 🚀 การติดตั้ง

### 1. ติดตั้ง Docker

#### Windows:
```bash
# ดาวน์โหลดและติดตั้ง Docker Desktop
# https://www.docker.com/products/docker-desktop
```

#### Linux:
```bash
# ติดตั้ง Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# ติดตั้ง Docker Compose
sudo apt-get install docker-compose-plugin

# เพิ่ม user ใน docker group
sudo usermod -aG docker $USER
```

#### Raspberry Pi:
```bash
# ติดตั้ง Docker
curl -fsSL https://get.docker.com -o get-docker.sh
sudo sh get-docker.sh

# ติดตั้ง dependencies
sudo apt-get install -y libatlas-base-dev libhdf5-dev

# เพิ่ม user ใน video group
sudo usermod -aG video $USER
```

---

## 🏃 การใช้งาน

### ขั้นตอนที่ 1: เตรียมไฟล์ Environment
```bash
# คัดลอกไฟล์ตัวอย่าง
cp .env.example .env

# แก้ไขค่าตามต้องการ
nano .env
```

### ขั้นตอนที่ 2: สร้างโฟลเดอร์สำหรับข้อมูล
```bash
mkdir -p data models backups
```

### ขั้นตอนที่ 3: Build และ Run

#### แบบ Production:
```bash
# Build image
docker-compose build

# Run services
docker-compose up -d

# ดู logs
docker-compose logs -f face-recognition
```

#### แบบ Development (hot reload):
```bash
# Run dev environment
docker-compose -f docker-compose.dev.yml up

# หยุดและลบ containers
docker-compose -f docker-compose.dev.yml down
```

### ขั้นตอนที่ 4: เข้าใช้งาน
```bash
# เปิดเบราว์เซอร์ไปที่
http://localhost:5000
```

---

## 🔧 คำสั่งที่ใช้บ่อย

### ดูสถานะ
```bash
# ดู running containers
docker-compose ps

# ดู resource usage
docker stats face_recognition_system

# ดู logs แบบ real-time
docker-compose logs -f
```

### เข้าไปใน Container
```bash
# เข้า shell
docker exec -it face_recognition_system bash

# รัน Python
docker exec -it face_recognition_system python

# ตรวจสอบกล้อง
docker exec -it face_recognition_system ls -l /dev/video*
```

### จัดการ Services
```bash
# หยุด services
docker-compose stop

# เริ่ม services
docker-compose start

# Restart services
docker-compose restart

# หยุดและลบ containers
docker-compose down

# ลบทั้ง containers และ volumes
docker-compose down -v
```

### Backup และ Restore
```bash
# รัน backup service
docker-compose --profile backup up -d

# Backup manual
docker-compose exec face-recognition tar -czf /backups/manual-backup.tar.gz /app/data

# Restore
docker cp backups/backup.tar.gz face_recognition_system:/app/
docker exec face_recognition_system tar -xzf /app/backup.tar.gz
```

---

## 🐛 การแก้ปัญหา

### กล้องไม่ทำงาน

#### Linux:
```bash
# ตรวจสอบกล้อง
ls -l /dev/video*

# ให้สิทธิ์กล้อง
sudo chmod 666 /dev/video0 /dev/video1

# เพิ่ม user ใน video group
sudo usermod -aG video $USER
```

#### Windows (WSL2):
```bash
# WSL2 ไม่รองรับ USB devices โดยตรง
# ใช้ USBIPD-WIN สำหรับ forward USB
# https://github.com/dorssel/usbipd-win
```

### GUI ไม่แสดง

#### Linux X11:
```bash
# อนุญาต X11 forwarding
xhost +local:docker

# Set DISPLAY variable
export DISPLAY=:0
```

### ปัญหา Memory
```bash
# เพิ่ม memory limit ใน docker-compose.yml
deploy:
  resources:
    limits:
      memory: 6G  # เพิ่มเป็น 6GB
```

### ปัญหา Permission
```bash
# แก้ไข ownership
sudo chown -R $USER:$USER data/ models/

# ปรับ permission
chmod -R 755 data/ models/
```

---

## 📊 Performance Tuning

### สำหรับ Raspberry Pi
```yaml
# ใน docker-compose.yml
deploy:
  resources:
    limits:
      cpus: '3.0'
      memory: 2G
```

### ใช้ GPU (NVIDIA)
```bash
# ติดตั้ง NVIDIA Container Toolkit
distribution=$(. /etc/os-release;echo $ID$VERSION_ID)
curl -s -L https://nvidia.github.io/nvidia-docker/gpgkey | sudo apt-key add -
curl -s -L https://nvidia.github.io/nvidia-docker/$distribution/nvidia-docker.list | \
  sudo tee /etc/apt/sources.list.d/nvidia-docker.list

sudo apt-get update && sudo apt-get install -y nvidia-container-toolkit
sudo systemctl restart docker
```

```yaml
# เพิ่มใน docker-compose.yml
deploy:
  resources:
    reservations:
      devices:
        - driver: nvidia
          count: 1
          capabilities: [gpu]
```

---

## 🔒 Security Best Practices

### 1. ใช้ non-root user
```dockerfile
# ใน Dockerfile
RUN useradd -m -u 1000 appuser
USER appuser
```

### 2. Network isolation
```yaml
# ใน docker-compose.yml
networks:
  face_recognition_network:
    driver: bridge
    internal: true  # ไม่อนุญาตให้เข้าถึง internet
```

### 3. Read-only filesystem
```yaml
volumes:
  - ./app:/app:ro  # read-only
```

### 4. ใช้ secrets
```bash
# สร้าง secrets
echo "your_secret_key" | docker secret create db_password -

# ใช้ใน docker-compose.yml
secrets:
  - db_password
```

---

## 📦 Production Deployment

### ใช้ Docker Swarm
```bash
# Initialize swarm
docker swarm init

# Deploy stack
docker stack deploy -c docker-compose.yml face_recognition

# Scale services
docker service scale face_recognition_face-recognition=3
```

### ใช้ Kubernetes
```bash
# สร้าง deployment
kubectl apply -f k8s/deployment.yaml

# Expose service
kubectl expose deployment face-recognition --type=LoadBalancer --port=5000
```

---

## 🔄 CI/CD Integration

### GitHub Actions Example
```yaml
name: Build and Push Docker Image

on:
  push:
    branches: [ main ]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Build image
        run: docker-compose build
      - name: Push to registry
        run: docker-compose push
```

---

## 📝 Monitoring

### ใช้ Docker Stats
```bash
# Real-time monitoring
docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}"
```

### ใช้ Prometheus + Grafana
```yaml
# เพิ่มใน docker-compose.yml
services:
  prometheus:
    image: prom/prometheus
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
  
  grafana:
    image: grafana/grafana
    ports:
      - "3000:3000"
```

---

## ℹ️ เพิ่มเติม

### ดู version
```bash
docker --version
docker-compose --version
```

### Clean up
```bash
# ลบ unused images
docker image prune -a

# ลบ unused volumes
docker volume prune

# ลบทุกอย่าง
docker system prune -a --volumes
```

### Export/Import Image
```bash
# Export
docker save face_recognition_system > face_recognition.tar

# Import
docker load < face_recognition.tar
```

---

## 🎯 Quick Start (TL;DR)

```bash
# Clone และเข้าโฟลเดอร์
cd face_mvp_basic

# Build และ Run
docker-compose up -d

# เปิดเบราว์เซอร์
http://localhost:5000

# ดู logs
docker-compose logs -f

# หยุด
docker-compose down
```

---

สำหรับข้อมูลเพิ่มเติม: https://docs.docker.com/
