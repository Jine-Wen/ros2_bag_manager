#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bag Manager Node - Handles bag recording, playback, and editing
Provides ROS2 services for web API integration
"""

import rclpy
from rclpy.node import Node
import os
import signal
import json
import logging
from datetime import datetime
from pathlib import Path
import subprocess
import threading
import time
from typing import List, Dict, Optional
import psutil

# 每個 segment 的最長錄製時間（秒），超過後自動切換至下一個 segment
SPLIT_INTERVAL_SECONDS = 15 * 60  # 15 minutes

# Use stdlib logging to avoid rclpy logger severity-switch crash
# (rclpy raises ValueError if severity changes between calls in same thread)
_log = logging.getLogger('bag_manager_node')
if not _log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter('[%(levelname)s] [bag_manager_node] %(message)s'))
    _log.addHandler(_handler)
    _log.setLevel(logging.DEBUG)

# 所有環境都在容器內，只需繼承容器的環境變數即可
# （容器啟動時已 source /opt/ros/humble/setup.bash，RMW/Zenoh 變數由 docker-compose 注入）
_ROS_ENV = os.environ.copy()



class BagManager(Node):
    def __init__(self):
        super().__init__('bag_manager_node')
        
        # Declare parameters
        self.declare_parameter('bag_storage_path', os.path.expanduser('~/ros2_bags'))
        self.declare_parameter('topics_to_record', ['/camera/image/compressed', '/kc1400/heading'])
        
        self.bag_storage_path = self.get_parameter('bag_storage_path').value
        self.topics_to_record = self.get_parameter('topics_to_record').value
        
        # Create bag storage directory if it doesn't exist
        Path(self.bag_storage_path).mkdir(parents=True, exist_ok=True)
        
        # State variables
        self.recording = False
        self.playback_process = None
        self.record_process = None
        self.current_recording_name = None   # 目前 segment 的相對路徑，如 test/test-1
        self.current_playback_file = None

        # Split-recording state
        self._split_base_name: Optional[str] = None  # 使用者輸入的名稱，如 test
        self._split_index: int = 0                   # 目前 segment 編號
        self._split_timer: Optional[threading.Timer] = None
        self._record_lock = threading.Lock()          # 保護 writer 切換的 thread-safe
        self._record_topics_map: Dict[str, str] = {} # {topic_name: topic_type}
        
        _log.info(f'Bag Manager initialized')
        _log.info(f'Storage path: {self.bag_storage_path}')
        _log.info(f'Topics to record: {self.topics_to_record}')
        
    def list_bags(self) -> List[Dict]:
        """List all available bag files (supports flat and parent/segment layouts)"""
        bags = []
        try:
            for item in Path(self.bag_storage_path).iterdir():
                if not item.is_dir():
                    continue
                if (item / 'metadata.yaml').exists():
                    # 舊式：直接在 storage 根目錄的 bag
                    bag_info = self._get_bag_info(item)
                    if bag_info:
                        bags.append(bag_info)
                else:
                    # 新式：parent 資料夾，內含 segment 子目錄
                    for subitem in sorted(item.iterdir()):
                        if subitem.is_dir() and (subitem / 'metadata.yaml').exists():
                            bag_info = self._get_bag_info(subitem, parent=item.name)
                            if bag_info:
                                bags.append(bag_info)
        except Exception as e:
            _log.error(f'Error listing bags: {e}')

        return sorted(bags, key=lambda x: x['created_time'], reverse=True)
    
    def _get_bag_info(self, bag_path: Path, parent: Optional[str] = None) -> Optional[Dict]:
        """Get information about a bag file.

        If *parent* is provided the bag lives inside a split-recording folder and
        its ``name`` will be reported as ``parent/bag_dir`` (e.g. ``test/test-1``).
        """
        try:
            # Get size
            size = sum(f.stat().st_size for f in bag_path.rglob('*') if f.is_file())

            # Get creation time
            created_time = bag_path.stat().st_ctime
            created_str = datetime.fromtimestamp(created_time).isoformat()

            # Parse metadata.yaml for duration and topics
            duration_sec = 0.0
            topics = []
            metadata_path = bag_path / 'metadata.yaml'
            if metadata_path.exists():
                try:
                    import yaml
                    with open(metadata_path, 'r') as f:
                        meta = yaml.safe_load(f)
                    info = meta.get('rosbag2_bagfile_information', {})
                    ns = info.get('duration', {}).get('nanoseconds', 0)
                    duration_sec = round(ns / 1e9, 3)
                    topics = [
                        t['topic_metadata']['name']
                        for t in info.get('topics_with_message_count', [])
                    ]
                except Exception as e:
                    _log.warning(f'Could not parse metadata: {e}')

            display_name = f"{parent}/{bag_path.name}" if parent else bag_path.name

            return {
                'name': display_name,
                'path': str(bag_path),
                'size': size,
                'size_mb': round(size / (1024 * 1024), 2),
                'created_time': created_time,
                'created_str': created_str,
                'duration': duration_sec,
                'topics': topics,
            }
        except Exception as e:
            _log.error(f'Error getting bag info for {bag_path}: {e}')
            return None
    
    # ------------------------------------------------------------------ #
    #  Split-recording helpers                                             #
    # ------------------------------------------------------------------ #

    def _open_writer_for_segment(self, index: int):
        """
        Create and open a rosbag2 SequentialWriter for segment *index*.
        Returns (writer, segment_relative_name) where segment_relative_name is
        e.g. ``test/test-1``.
        """
        import rosbag2_py
        segment_dir_name = f"{self._split_base_name}-{index}"
        segment_path = Path(self.bag_storage_path) / self._split_base_name / segment_dir_name

        storage_options = rosbag2_py.StorageOptions(uri=str(segment_path), storage_id='sqlite3')
        converter_options = rosbag2_py.ConverterOptions('', '')
        writer = rosbag2_py.SequentialWriter()
        writer.open(storage_options, converter_options)

        for topic_name, topic_type in self._record_topics_map.items():
            topic_meta = rosbag2_py.TopicMetadata(
                name=topic_name,
                type=topic_type,
                serialization_format='cdr'
            )
            writer.create_topic(topic_meta)

        return writer, f"{self._split_base_name}/{segment_dir_name}"

    def _rotate_segment(self):
        """Called by the split timer to switch to the next segment.

        Strategy (zero-gap rotation):
        1. Prepare the *new* writer **outside** the lock → I/O does not block callbacks.
        2. Atomically swap old ↔ new writer **inside** the lock → lock held for microseconds.
        3. Close the *old* writer outside the lock → flush does not block callbacks.
        """
        if not self.recording:
            return

        next_index = self._split_index + 1

        # ── Step 1: open next writer BEFORE acquiring the lock ──────────
        try:
            new_writer, segment_rel = self._open_writer_for_segment(next_index)
        except Exception as e:
            _log.error(f'Failed to open next segment (index={next_index}): {e}')
            # Keep recording on current segment; retry at next interval
            self._schedule_split()
            return

        # ── Step 2: atomic pointer swap (lock held for nanoseconds) ─────
        with self._record_lock:
            if not self.recording:
                # Recording was stopped while we were preparing the new writer
                try:
                    new_writer.close()
                except Exception:
                    pass
                return
            old_writer = self._record_writer
            self._split_index = next_index
            self._record_writer = new_writer          # ← atomic swap
            self.current_recording_name = segment_rel

        # ── Step 3: flush & close old writer outside the lock ───────────
        try:
            old_writer.close()
        except Exception as e:
            _log.warning(f'Segment close warning: {e}')

        _log.info(f'Auto-split: rotated to segment {segment_rel}')
        self._schedule_split()

    def _schedule_split(self):
        """Arm a one-shot timer for the next segment rotation."""
        if self._split_timer:
            self._split_timer.cancel()
        self._split_timer = threading.Timer(SPLIT_INTERVAL_SECONDS, self._rotate_segment)
        self._split_timer.daemon = True
        self._split_timer.start()

    def _cancel_split_timer(self):
        if self._split_timer:
            self._split_timer.cancel()
            self._split_timer = None

    # ------------------------------------------------------------------ #
    #  Recording                                                           #
    # ------------------------------------------------------------------ #

    def start_recording(self, bag_name: Optional[str] = None, topics: Optional[List[str]] = None) -> Dict:
        """Start recording using rosbag2_py Writer + rclpy subscriptions.

        Recordings are automatically split every SPLIT_INTERVAL_SECONDS into
        consecutive segments stored as::

            <storage>/<bag_name>/<bag_name>-1/
            <storage>/<bag_name>/<bag_name>-2/
            ...
        """
        if self.recording:
            return {'success': False, 'message': 'Already recording'}

        try:
            if not bag_name:
                bag_name = f"recording_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

            parent_path = Path(self.bag_storage_path) / bag_name
            if parent_path.exists():
                return {'success': False, 'message': f'Bag already exists: {bag_name}'}

            # Create parent directory
            parent_path.mkdir(parents=True, exist_ok=True)

            record_topics = list(topics) if topics else list(self.topics_to_record)

            import rosbag2_py
            from rclpy.serialization import serialize_message
            from rosidl_runtime_py.utilities import get_message

            # Discover topic types
            self._record_topics_map = {}
            for topic_name in record_topics:
                topic_type = None
                for attempt in range(5):
                    infos = self.get_topic_names_and_types()
                    for name, types in infos:
                        if name == topic_name and types:
                            topic_type = types[0]
                            break
                    if topic_type:
                        break
                    _log.info(f'Waiting for topic type: {topic_name} (attempt {attempt+1}/5)')
                    time.sleep(0.5)
                if topic_type:
                    self._record_topics_map[topic_name] = topic_type
                else:
                    _log.warning(f'Cannot find type for topic: {topic_name}')

            if not self._record_topics_map:
                parent_path.rmdir()
                return {'success': False, 'message': 'No valid topics found'}

            # Open the first segment
            self._split_base_name = bag_name
            self._split_index = 1
            writer, segment_rel = self._open_writer_for_segment(1)
            self._record_writer = writer

            # Create subscriptions (shared across all segments)
            self._record_subs = []

            def make_callback(t_name):
                def cb(msg):
                    with self._record_lock:
                        if not self._record_writer:
                            return
                        try:
                            data = serialize_message(msg)
                            if hasattr(msg, 'header') and hasattr(msg.header, 'stamp') \
                                    and (msg.header.stamp.sec != 0 or msg.header.stamp.nanosec != 0):
                                ts = msg.header.stamp.sec * 10**9 + msg.header.stamp.nanosec
                            else:
                                ts = self.get_clock().now().nanoseconds
                            self._record_writer.write(t_name, data, ts)
                        except Exception:
                            pass
                return cb

            for topic_name, topic_type in self._record_topics_map.items():
                try:
                    msg_class = get_message(topic_type)
                    sub = self.create_subscription(msg_class, topic_name, make_callback(topic_name), 10)
                    self._record_subs.append(sub)
                except Exception as e:
                    _log.warning(f'Cannot subscribe {topic_name}: {e}')

            self.recording = True
            self.current_recording_name = segment_rel
            self.record_process = None

            # Arm the auto-split timer
            self._schedule_split()

            _log.info(f'Started recording: {segment_rel} topics: {list(self._record_topics_map.keys())}')
            _log.info(f'Auto-split every {SPLIT_INTERVAL_SECONDS}s ({SPLIT_INTERVAL_SECONDS//60} minutes)')
            return {
                'success': True,
                'message': f'Recording started: {bag_name}',
                'bag_name': bag_name,
                'current_segment': segment_rel,
            }

        except Exception as e:
            _log.error(f'Error starting recording: {e}')
            return {'success': False, 'message': str(e)}

    def stop_recording(self) -> Dict:
        """Stop recording"""
        if not self.recording:
            return {'success': False, 'message': 'Not recording'}

        try:
            # Cancel the auto-split timer first so no new segment rotation occurs
            self._cancel_split_timer()

            # Signal recording is done before destroying subs so the callback
            # stops writing immediately
            self.recording = False

            # Destroy subscriptions to stop incoming data
            if hasattr(self, '_record_subs'):
                for sub in self._record_subs:
                    try:
                        self.destroy_subscription(sub)
                    except Exception:
                        pass
                self._record_subs = []

            # Close writer under lock to avoid racing with any in-flight callback
            with self._record_lock:
                if hasattr(self, '_record_writer') and self._record_writer:
                    try:
                        self._record_writer.close()
                    except Exception as e:
                        _log.warning(f'Writer close warning: {e}')
                    self._record_writer = None

            # Fallback: kill subprocess if somehow still running
            if self.record_process:
                try:
                    os.killpg(os.getpgid(self.record_process.pid), signal.SIGINT)
                    self.record_process.wait(timeout=5)
                except Exception:
                    self.record_process.kill()
                self.record_process = None

            base_name = self._split_base_name
            self._split_base_name = None
            self._split_index = 0
            self._record_topics_map = {}
            _log.info(f'Stopped recording: {base_name}')
            return {'success': True, 'message': f'Recording stopped: {base_name}', 'bag_name': base_name}

        except Exception as e:
            _log.error(f'Error stopping recording: {e}')
            self.recording = False
            return {'success': False, 'message': str(e)}

    def play_bag(self, bag_name: str) -> Dict:
        """Play a bag file using rosbag2_py Reader + rclpy publishers"""
        if hasattr(self, '_playback_thread') and self._playback_thread and self._playback_thread.is_alive():
            return {'success': False, 'message': 'Already playing a bag'}

        try:
            bag_path = Path(self.bag_storage_path) / bag_name
            if not bag_path.exists():
                return {'success': False, 'message': f'Bag not found: {bag_name}'}

            self._playback_stop = False
            self.playback_process = True  # flag for status check

            def play_thread():
                import rosbag2_py
                from rclpy.serialization import deserialize_message
                from rosidl_runtime_py.utilities import get_message

                try:
                    storage_options = rosbag2_py.StorageOptions(uri=str(bag_path), storage_id='sqlite3')
                    converter_options = rosbag2_py.ConverterOptions('', '')
                    reader = rosbag2_py.SequentialReader()
                    reader.open(storage_options, converter_options)

                    topic_types = {}
                    publishers = {}
                    for topic_meta in reader.get_all_topics_and_types():
                        topic_types[topic_meta.name] = topic_meta.type
                        try:
                            msg_class = get_message(topic_meta.type)
                            pub = self.create_publisher(msg_class, topic_meta.name, 10)
                            publishers[topic_meta.name] = (pub, msg_class)
                        except Exception as e:
                            _log.warning(f'Cannot create publisher for {topic_meta.name}: {e}')

                    metadata = reader.get_metadata()
                    bag_start_ns = metadata.starting_time.nanoseconds

                    while not self._playback_stop:
                        reader.seek(bag_start_ns)
                        last_bag_ts = None
                        last_wall_ts = None

                        while reader.has_next() and not self._playback_stop:
                            topic_name, data, timestamp = reader.read_next()

                            # Throttle to real-time based on original timestamps
                            if last_bag_ts is not None:
                                delay = (timestamp - last_bag_ts) / 1e9
                                elapsed = time.time() - last_wall_ts
                                sleep_time = delay - elapsed
                                if 0 < sleep_time < 5.0:
                                    time.sleep(sleep_time)
                            last_bag_ts = timestamp
                            last_wall_ts = time.time()

                            if topic_name in publishers:
                                pub, msg_class = publishers[topic_name]
                                try:
                                    msg = deserialize_message(data, msg_class)
                                    pub.publish(msg)
                                except Exception:
                                    pass

                except Exception as e:
                    _log.error(f'Playback error: {e}')
                finally:
                    for pub, _ in publishers.values():
                        try:
                            self.destroy_publisher(pub)
                        except Exception:
                            pass
                    self.playback_process = None
                    self.current_playback_file = None
                    _log.info('Playback finished')

            self._playback_thread = threading.Thread(target=play_thread, daemon=True)
            self._playback_thread.start()
            self.current_playback_file = bag_name
            _log.info(f'Started playback: {bag_name}')
            return {'success': True, 'message': f'Playback started: {bag_name}', 'bag_name': bag_name}

        except Exception as e:
            _log.error(f'Error starting playback: {e}')
            return {'success': False, 'message': str(e)}

    def stop_playback(self) -> Dict:
        """Stop playback"""
        if not self.playback_process:
            return {'success': False, 'message': 'No playback in progress'}

        try:
            self._playback_stop = True
            if hasattr(self, '_playback_thread') and self._playback_thread:
                self._playback_thread.join(timeout=3)
            self.playback_process = None
            self.current_playback_file = None
            _log.info('Playback stopped')
            return {'success': True, 'message': 'Playback stopped'}
        
        except Exception as e:
            _log.error(f'Error stopping playback: {e}')
            if self.playback_process:
                self.playback_process.kill()
            self.playback_process = None
            return {'success': False, 'message': str(e)}
    
    def trim_bag(self, bag_name: str, start_time: float, end_time: float,
                 output_name: Optional[str] = None) -> Dict:
        """
        Trim a bag file using rosbag2_py API directly.
        start_time / end_time are in seconds relative to bag start.
        """
        try:
            bag_path = Path(self.bag_storage_path) / bag_name

            if not bag_path.exists():
                return {'success': False, 'message': f'Bag not found: {bag_name}'}

            # Generate output name
            if not output_name:
                output_name = f"{bag_name}_trimmed_{datetime.now().strftime('%H%M%S')}"

            output_path = Path(self.bag_storage_path) / output_name

            # Remove output path if exists (rosbag2 won't overwrite)
            if output_path.exists():
                import shutil
                shutil.rmtree(output_path)

            _log.info(f'Trimming {bag_name}: {start_time}s ~ {end_time}s -> {output_name}')

            try:
                import rosbag2_py
                from rclpy.serialization import deserialize_message
            except ImportError as e:
                return {'success': False, 'message': f'rosbag2_py not available: {e}'}

            # ── Open source bag ──────────────────────────────────────
            storage_options_r = rosbag2_py.StorageOptions(
                uri=str(bag_path), storage_id='sqlite3')
            converter_options = rosbag2_py.ConverterOptions(
                input_serialization_format='cdr',
                output_serialization_format='cdr')

            reader = rosbag2_py.SequentialReader()
            reader.open(storage_options_r, converter_options)

            # Get metadata to find bag start time
            metadata = reader.get_metadata()
            bag_start_ns = metadata.starting_time.nanoseconds

            # Convert relative seconds to absolute nanoseconds
            start_ns = bag_start_ns + int(start_time * 1e9)
            end_ns   = bag_start_ns + int(end_time   * 1e9)

            # Seek to start offset
            reader.seek(start_ns)

            # Get all topic info
            topic_types = reader.get_all_topics_and_types()

            # ── Open output bag ──────────────────────────────────────
            storage_options_w = rosbag2_py.StorageOptions(
                uri=str(output_path), storage_id='sqlite3')

            writer = rosbag2_py.SequentialWriter()
            writer.open(storage_options_w, converter_options)

            # Create topics in output bag
            for topic_type in topic_types:
                writer.create_topic(topic_type)

            # ── Copy messages in time range ──────────────────────────
            msg_count = 0
            while reader.has_next():
                (topic, data, timestamp_ns) = reader.read_next()
                if timestamp_ns > end_ns:
                    break
                writer.write(topic, data, timestamp_ns)
                msg_count += 1

            del writer  # flush & close
            del reader

            _log.info(f'Trim complete: {output_name} ({msg_count} messages)')

            return {
                'success': True,
                'message': f'剪輯完成：共 {msg_count} 則訊息',
                'output_name': output_name,
                'message_count': msg_count,
            }

        except Exception as e:
            _log.error(f'Error trimming bag: {e}')
            # Clean up incomplete output
            if output_path and output_path.exists():
                import shutil
                shutil.rmtree(output_path, ignore_errors=True)
            return {'success': False, 'message': str(e)}
    
    def delete_bag(self, bag_name: str) -> Dict:
        """Delete a bag file or segment.

        *bag_name* may be:
        - ``test``        → deletes the entire parent folder (all segments)
        - ``test/test-1`` → deletes only that segment; removes parent folder if now empty
        """
        try:
            import shutil
            bag_path = Path(self.bag_storage_path) / bag_name

            if not bag_path.exists():
                return {'success': False, 'message': f'Bag not found: {bag_name}'}

            shutil.rmtree(bag_path)
            _log.info(f'Deleted bag: {bag_name}')

            # If a segment was deleted, remove parent folder when empty
            parent = bag_path.parent
            if parent != Path(self.bag_storage_path) and parent.exists():
                remaining = list(parent.iterdir())
                if not remaining:
                    parent.rmdir()
                    _log.info(f'Removed empty parent folder: {parent.name}')

            return {'success': True, 'message': f'Bag deleted: {bag_name}'}

        except Exception as e:
            _log.error(f'Error deleting bag: {e}')
            return {'success': False, 'message': str(e)}
    
    def get_status(self) -> Dict:
        """Get current manager status"""
        return {
            'recording': self.recording,
            'current_recording': self._split_base_name,           # 使用者命名的 bag（父資料夾）
            'current_segment': self.current_recording_name,       # 目前錄製中的 segment，如 test/test-1
            'playing': self.playback_process is not None,
            'current_playback': self.current_playback_file,
            'storage_path': self.bag_storage_path,
            'topics': self.topics_to_record
        }


def main(args=None):
    rclpy.init(args=args)
    
    bag_manager = BagManager()
    
    try:
        rclpy.spin(bag_manager)
    except KeyboardInterrupt:
        pass
    finally:
        bag_manager.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
