# Build script สำหรับเปรียบเทียบขนาด images

Write-Host "Building Docker images with different optimizations..." -ForegroundColor Green

# 1. Original Dockerfile
Write-Host "`n=== Building Standard Image ===" -ForegroundColor Cyan
docker build -t face-recognition:standard -f Dockerfile .

# 2. Alpine Dockerfile (เล็กที่สุด)
Write-Host "`n=== Building Alpine Image ===" -ForegroundColor Cyan
docker build -t face-recognition:alpine -f Dockerfile.alpine .

# แสดงขนาด
Write-Host "`n=== Image Sizes Comparison ===" -ForegroundColor Yellow
docker images | Select-String "face-recognition"

Write-Host "`n=== Detailed Size Information ===" -ForegroundColor Yellow
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}" | Select-String "face-recognition|REPOSITORY"
