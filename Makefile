# Makefile สำหรับจัดการ Docker commands

.PHONY: help build up down restart logs shell clean backup

# Variables
COMPOSE_FILE = docker-compose.yml
COMPOSE_DEV = docker-compose.dev.yml
PROJECT_NAME = face_recognition

help: ## แสดงความช่วยเหลือ
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-15s\033[0m %s\n", $$1, $$2}'

build: ## Build Docker images
	docker-compose -f $(COMPOSE_FILE) build

up: ## เริ่ม services (production)
	docker-compose -f $(COMPOSE_FILE) up -d
	@echo "✅ Services started. Web: http://localhost:5000"

down: ## หยุด services
	docker-compose -f $(COMPOSE_FILE) down

restart: ## Restart services
	docker-compose -f $(COMPOSE_FILE) restart

logs: ## ดู logs
	docker-compose -f $(COMPOSE_FILE) logs -f

ps: ## ดูสถานะ containers
	docker-compose -f $(COMPOSE_FILE) ps

shell: ## เข้า bash shell
	docker exec -it face_recognition_system bash

dev: ## เริ่ม development mode
	docker-compose -f $(COMPOSE_DEV) up

dev-down: ## หยุด development mode
	docker-compose -f $(COMPOSE_DEV) down

clean: ## ลบ containers, volumes, และ images
	docker-compose -f $(COMPOSE_FILE) down -v
	docker system prune -f

backup: ## Backup database
	@mkdir -p backups
	docker-compose exec face-recognition tar -czf /app/backups/backup-$$(date +%Y%m%d-%H%M%S).tar.gz /app/data
	@echo "✅ Backup completed in backups/"

stats: ## แสดง resource usage
	docker stats face_recognition_system

install: ## ติดตั้งครั้งแรก
	@mkdir -p data models backups
	@cp .env.example .env || true
	@echo "✅ Setup complete. Please edit .env file"

all: install build up ## ติดตั้งและรันทุกอย่าง
