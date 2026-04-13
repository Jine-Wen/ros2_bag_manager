FROM ros:humble

# Set non-interactive mode
ENV DEBIAN_FRONTEND=noninteractive

# Install ROS2 + Python dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-pip \
    curl \
    gnupg \
    ros-humble-ros2bag \
    ros-humble-rosbag2-transport \
    ros-humble-rosbag2-storage \
    ros-humble-rclpy \
    ros-humble-rmw-zenoh-cpp \
    ros-humble-foxglove-bridge \
    ros-humble-std-msgs \
    ros-humble-sensor-msgs \
    ros-humble-nav-msgs \
    ros-humble-geometry-msgs \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 20
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y --no-install-recommends nodejs && \
    rm -rf /var/lib/apt/lists/*

# -------------------------------------------------------
# 額外的 ROS2 message packages（需要時取消註解或 build-arg 傳入）
# 例如：
#   docker compose build --build-arg EXTRA_ROS_PACKAGES="ros-humble-sensor-msgs ros-humble-nav-msgs"
# -------------------------------------------------------
ARG EXTRA_ROS_PACKAGES=""
RUN if [ -n "$EXTRA_ROS_PACKAGES" ]; then \
        apt-get update && apt-get install -y --no-install-recommends $EXTRA_ROS_PACKAGES \
        && rm -rf /var/lib/apt/lists/*; \
    fi

WORKDIR /app

# Copy project files (only bag_manager_service, not the entire src)
COPY src/bag_manager_service/ /app/src/bag_manager_service/
COPY bag_manager_web/ /app/bag_manager_web/

# 內建預設 zenoh-config，不依賴 submodule 是否有被 clone
# （docker-compose volume mount 有的話會覆蓋，沒有也能正常運作）
RUN mkdir -p /app/zenoh-config
RUN printf '%s\n' \
    '{' \
    '    mode: "router",' \
    '    listen: { endpoints: ["tcp/0.0.0.0:7447"] },' \
    '    connect: { endpoints: [] },' \
    '    scouting: { multicast: { enabled: true } },' \
    '    transport: { shared_memory: { enabled: false } }' \
    '}' \
    > /app/zenoh-config/zenoh-router.json5

RUN printf '%s\n' \
    '{' \
    '    mode: "peer",' \
    '    connect: { endpoints: ["tcp/localhost:7447"] },' \
    '    scouting: { multicast: { enabled: true } },' \
    '    transport: { shared_memory: { enabled: false } }' \
    '}' \
    > /app/zenoh-config/zenoh-session.json5

# Install Python dependencies for API server
RUN pip install --no-cache-dir \
    fastapi==0.104.1 \
    uvicorn==0.24.0 \
    pydantic==2.5.0 \
    python-multipart==0.0.6

# Install ROS2 bag_manager_service package
WORKDIR /app/src/bag_manager_service
RUN pip install -e .

# Install frontend Node.js dependencies
WORKDIR /app/bag_manager_web
RUN npm install

# Create bag storage directory
RUN mkdir -p /root/ros2_bags

EXPOSE 8000
EXPOSE 8765
EXPOSE 5173

WORKDIR /app
CMD ["bash", "-c", "\
    source /opt/ros/humble/setup.bash && \
    ros2 run foxglove_bridge foxglove_bridge --ros-args -p port:=8765 & \
    cd /app/bag_manager_web && npm run dev -- --host 0.0.0.0 & \
    python3 /app/bag_manager_web/api_server.py \
"]
