#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bag Manager Web API - FastAPI backend for bag management web interface
"""

import os
import asyncio
import json
import subprocess
import glob
from fastapi import FastAPI, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import List, Optional, Dict, Set
import rclpy
from rclpy.executors import SingleThreadedExecutor
from rclpy.subscription import Subscription
import threading
from pathlib import Path
import sys
import time
from collections import deque

# Import the bag manager
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../src/bag_manager_service'))
from bag_manager_service.bag_manager_node import BagManager


# ========== Pydantic Models ==========
class BagInfo(BaseModel):
    name: str
    path: str
    size: int
    size_mb: float
    created_time: float
    created_str: str
    duration: float = 0.0
    topics: List[str] = []


class RecordingRequest(BaseModel):
    bag_name: Optional[str] = None
    topics: Optional[List[str]] = None


class PlaybackRequest(BaseModel):
    bag_name: str


class TrimRequest(BaseModel):
    bag_name: str
    start_time: float
    end_time: float
    output_name: Optional[str] = None


class DeleteRequest(BaseModel):
    bag_name: str


class StatusResponse(BaseModel):
    recording: bool
    current_recording: Optional[str] = None
    current_segment: Optional[str] = None   # 目前錄製中的 segment，如 test/test-1
    playing: bool
    current_playback: Optional[str] = None
    storage_path: str
    topics: List[str]


# ========== FastAPI App ==========
app = FastAPI(title="ROS2 Bag Manager API", version="1.0.0")

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global bag manager instance
bag_manager = None
ros_thread = None


def init_ros_node():
    """Initialize ROS2 node in a separate thread"""
    global bag_manager, ros_thread
    
    rclpy.init()
    bag_manager = BagManager()
    
    # Create executor
    executor = SingleThreadedExecutor()
    executor.add_node(bag_manager)
    
    # Spin in background thread
    def spin():
        try:
            executor.spin()
        except:
            pass
    
    ros_thread = threading.Thread(target=spin, daemon=True)
    ros_thread.start()


@app.on_event("startup")
async def startup_event():
    """Initialize ROS2 on startup"""
    init_ros_node()
    print("✅ Bag Manager API started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup ROS2 on shutdown"""
    if bag_manager:
        # 確保錄製中的 bag 正確關閉，避免 metadata 損壞
        if bag_manager.recording:
            try:
                bag_manager.stop_recording()
            except Exception as e:
                print(f"⚠️ Warning: Failed to stop recording on shutdown: {e}")
        # 確保播放中的 bag 正確停止
        if bag_manager.playback_process:
            try:
                bag_manager.stop_playback()
            except Exception as e:
                print(f"⚠️ Warning: Failed to stop playback on shutdown: {e}")
        bag_manager.destroy_node()
    rclpy.shutdown()


# ========== API Endpoints ==========

@app.get("/api/bags", response_model=List[BagInfo])
async def list_bags():
    """List all available bag files"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")
    
    bags = bag_manager.list_bags()
    return bags


@app.get("/api/status", response_model=StatusResponse)
async def get_status():
    """Get current manager status"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")
    
    status = bag_manager.get_status()
    return StatusResponse(**status)


@app.post("/api/record/start")
async def start_recording(request: RecordingRequest):
    """Start recording a new bag"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")
    
    result = bag_manager.start_recording(request.bag_name, request.topics)
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result


@app.post("/api/record/stop")
async def stop_recording():
    """Stop recording"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")
    
    result = bag_manager.stop_recording()
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result


@app.post("/api/playback/start")
async def start_playback(request: PlaybackRequest):
    """Start playing a bag file"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")
    
    result = bag_manager.play_bag(request.bag_name)
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result


@app.post("/api/playback/stop")
async def stop_playback():
    """Stop playback"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")
    
    result = bag_manager.stop_playback()
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result


@app.post("/api/trim")
async def trim_bag(request: TrimRequest):
    """Trim a bag file (runs synchronously, may take a while)"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")

    result = await asyncio.get_event_loop().run_in_executor(
        None,
        lambda: bag_manager.trim_bag(
            request.bag_name,
            request.start_time,
            request.end_time,
            request.output_name
        )
    )

    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])

    return result


@app.delete("/api/bags/{bag_name}")
async def delete_bag(bag_name: str):
    """Delete a bag file"""
    if not bag_manager:
        raise HTTPException(status_code=503, detail="Bag Manager not initialized")
    
    result = bag_manager.delete_bag(bag_name)
    
    if not result['success']:
        raise HTTPException(status_code=400, detail=result['message'])
    
    return result


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        'status': 'healthy',
        'bag_manager_initialized': bag_manager is not None
    }


@app.get("/api/topics")
async def list_ros_topics():
    """List currently available ROS2 topics"""
    try:
        # 使用與 bag_manager_node 相同的動態 env
        from bag_manager_service.bag_manager_node import _ROS_ENV
        result = subprocess.run(
            ['bash', '-c', 'ros2 topic list'],
            capture_output=True, text=True, timeout=10,
            env=_ROS_ENV
        )
        topics = [t.strip() for t in result.stdout.strip().split('\n') if t.strip()]
        return {'topics': topics}
    except Exception as e:
        return {'topics': [], 'error': str(e)}


# ==================== WebSocket Endpoints ====================

class ConnectionManager:
    def __init__(self):
        self.active_connections = set()
        self.subscribed_topics = {}
        self._guardian_connections: Set[WebSocket] = set()  # 守護連線（視窗關閉偵測用）

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.add(websocket)
        self.subscribed_topics[websocket] = set()

    def disconnect(self, websocket: WebSocket):
        self.active_connections.discard(websocket)
        if websocket in self.subscribed_topics:
            del self.subscribed_topics[websocket]

    async def connect_guardian(self, websocket: WebSocket):
        await websocket.accept()
        self._guardian_connections.add(websocket)

    def disconnect_guardian(self, websocket: WebSocket):
        self._guardian_connections.discard(websocket)
        # 視窗關閉不自動停止錄製，錄製在背景持續進行直到使用者手動停止
        if not self._guardian_connections and bag_manager and bag_manager.recording:
            print("ℹ️  All browser windows closed, recording continues in background.")
    
    async def broadcast(self, message: dict, topic: str):
        for connection in self.active_connections:
            if topic in self.subscribed_topics.get(connection, set()):
                try:
                    await connection.send_json(message)
                except:
                    pass
    
    def subscribe(self, websocket: WebSocket, topics: list):
        if websocket not in self.subscribed_topics:
            self.subscribed_topics[websocket] = set()
        self.subscribed_topics[websocket].update(topics)


manager = ConnectionManager()


@app.websocket("/ws/guardian")
async def guardian_websocket(websocket: WebSocket):
    """守護 WebSocket：視窗關閉時自動停止錄製"""
    await manager.connect_guardian(websocket)
    try:
        while True:
            # 等待心跳 ping，超過 15 秒沒收到視為斷線
            await asyncio.wait_for(websocket.receive_text(), timeout=15.0)
    except (WebSocketDisconnect, asyncio.TimeoutError, Exception):
        pass
    finally:
        manager.disconnect_guardian(websocket)


@app.websocket("/ws/topics")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint for real-time topic streaming"""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            message = json.loads(data)
            
            if message.get('action') == 'subscribe':
                topics = message.get('topics', [])
                manager.subscribe(websocket, topics)
                await websocket.send_json({
                    'type': 'subscribe_ack',
                    'topics': topics
                })
            
            elif message.get('action') == 'unsubscribe':
                topics = message.get('topics', [])
                for topic in topics:
                    if websocket in manager.subscribed_topics:
                        manager.subscribed_topics[websocket].discard(topic)
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        manager.disconnect(websocket)


# 后台数据推送任务
async def push_topic_data():
    """Periodically push topic data to connected clients"""
    while True:
        try:
            # 模拟推送 topic 数据
            mock_data = {
                '/camera/image/compressed': {
                    'topic': '/camera/image/compressed',
                    'width': 1280,
                    'height': 720,
                    'fps': 30,
                    'timestamp': time.time()
                },
                '/kc1400/heading': {
                    'topic': '/kc1400/heading',
                    'value': 123.45 + (time.time() % 10),
                    'timestamp': time.time()
                }
            }
            
            for topic, data in mock_data.items():
                await manager.broadcast(data, topic)
            await asyncio.sleep(0.1)
        except Exception as e:
            print(f"Error pushing data: {e}")
            await asyncio.sleep(1)


# 在启动时启动数据推送任务
@app.on_event("startup")
async def add_background_tasks():
    """Add background tasks on startup"""
    asyncio.create_task(push_topic_data())


if __name__ == "__main__":
    import uvicorn
    
    # Get configuration from environment
    host = os.getenv('API_HOST', '0.0.0.0')
    port = int(os.getenv('API_PORT', 8000))
    
    print(f"🚀 Starting Bag Manager API on {host}:{port}")
    uvicorn.run(app, host=host, port=port)
