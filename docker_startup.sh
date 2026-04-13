#!/bin/bash
# Docker Compose 完整啟動與測試指南

echo "========================================="
echo "🚀 ROS2 Bag Manager Docker 啟動與驗證"
echo "========================================="
echo ""

# 1. 停止舊的容器
echo "1️⃣  清理舊容器..."
cd /home/jetseaai/ros2_bag_manager/Docker/bag_manager
docker-compose down --remove-orphans 2>/dev/null
echo "✅ 清理完成"
echo ""

# 2. 啟動新的 stack
echo "2️⃣  啟動 Docker Compose Stack..."
docker-compose up -d
echo "✅ Stack 已啟動"
echo ""

# 3. 等待服務啟動
echo "3️⃣  等待服務啟動（最多 20 秒）..."
for i in {1..20}; do
    if curl -s http://localhost:8000/api/health > /dev/null 2>&1; then
        echo "✅ API 服務已啟動（${i} 秒）"
        break
    fi
    sleep 1
done
echo ""

# 4. 驗證容器狀態
echo "4️⃣  容器狀態："
docker ps --filter "name=bag_manager" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
echo ""

# 5. API 健康檢查
echo "5️⃣  API 健康檢查："
HEALTH=$(curl -s http://localhost:8000/api/health)
echo "   $HEALTH"
echo ""

# 6. 列出 Bags
echo "6️⃣  列出現有 Bags："
BAGS=$(curl -s http://localhost:8000/api/bags)
echo "   $BAGS"
echo ""

# 7. 提供訪問信息
echo "========================================="
echo "✅ Bag Manager 已成功啟動！"
echo "========================================="
echo ""
echo "📍 訪問地址："
echo "   🌐 Web 前端：http://localhost:5173"
echo "   🔌 API 端點：http://localhost:8000"
echo "   💚 健康檢查：http://localhost:8000/api/health"
echo "   📁 Bags API：http://localhost:8000/api/bags"
echo ""
echo "📋 有用命令："
echo "   查看 API 日誌：    docker logs -f bag_manager_api"
echo "   查看前端日誌：    docker logs -f bag_manager_web"
echo "   進入 API 容器：   docker exec -it bag_manager_api bash"
echo "   停止服務：        cd Docker/bag_manager && docker-compose down"
echo ""
