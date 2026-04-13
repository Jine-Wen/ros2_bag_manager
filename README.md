# ROS2 Bag Manager
![ROS2 Bag Manager Panel](docs/web.png)

A web-based tool for recording, playing, trimming, and managing ROS2 bag files — all through a browser interface. Built on ROS2 Humble with Zenoh middleware, FastAPI backend, and React frontend.

---

## Web Interface

### 📋 Bag List
> View all recorded bags with metadata.

![Bag List Panel](docs/bag_list.png)

- Displays bag name, size (MB), duration, creation time, and topic count
- Delete bags directly from the list
- Click a bag to preview its topics

---

### ⏺ Recording
> Select topics from live ROS2 topic list and start recording.

![Recording Panel](docs/record.png)

- Auto-fetches all available ROS2 topics
- Select one or more topics to record
- Custom bag name or auto-generated timestamp name (`recording_YYYYMMDD_HHmmss`)
- Recording state shown with animated indicator

---

### ▶ Playback
> Play a recorded bag and monitor it in Foxglove Studio.

![Playback Panel](docs/play.png)

- Select any bag from the list
- Real-time progress bar with elapsed / total duration
- Timestamps displayed as `MM:SS` or `H:MM:SS` (ms shown if non-integer)
- Playback republishes topics to ROS2 — connect [Foxglove Studio](https://app.foxglove.dev) to `ws://localhost:8765` to visualize

---

### ✂ Trim
> Trim a bag to a specific time range.

![Trim Panel](docs/trim.png)

- Select source bag and output name
- Set start/end time in seconds
- Visual yellow range indicator
- Output saved as a new bag (original preserved)

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    bag_manager                       │
│  (Docker container: bag_manager:latest)              │
│                                                      │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────┐  │
│  │  Vite Dev   │  │   FastAPI    │  │  Foxglove  │  │
│  │  :5173      │  │  api_server  │  │  Bridge    │  │
│  │  (React UI) │  │  :8000       │  │  :8765     │  │
│  └──────┬──────┘  └──────┬───────┘  └─────┬──────┘  │
│         │  proxy /api    │                │          │
│         └────────────────┘                │          │
└────────────────────────────────┬───────────────────── ┘
                                 │ RMW_ZENOH_CPP
┌────────────────────────────────▼──────────────────────┐
│              bag_manager_zenoh_router                  │
│  (same image, command override → rmw_zenohd :7447)     │
└───────────────────────────────────────────────────────┘
```

> When deploying alongside another ROS2 project that already runs its own zenoh router,
> remove the `zenoh_router` service from `docker-compose.yml`. The `bag_manager` container
> will connect to the external router via `ZENOH_SESSION_CONFIG_URI` (all services share
> the same host network via `network_mode: host`).

---

## Project Structure

```
ros2_bag_manager/
├── README.md
├── docs/                           # Screenshots for README
├── Docker/bag_manager/
│   ├── Dockerfile                  # Single image: ROS2 Humble + Node.js 20 + Python
│   └── docker-compose.yml          # 2 services: zenoh_router + bag_manager
├── bag_manager_web/
│   ├── api_server.py               # FastAPI backend (recording, playback, trim)
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── postcss.config.js
│   └── src/
│       ├── App.jsx                 # Main layout, toast notifications
│       ├── api.js                  # Axios API client
│       ├── index.css
│       ├── main.jsx
│       ├── components/
│       │   └── Panels.jsx          # BagListPanel, RecordingPanel, PlaybackPanel, TrimPanel
│       └── hooks/
│           └── useApi.js
├── src/bag_manager_service/        # ROS2 Python package
│   └── bag_manager_service/
│       └── bag_manager_node.py     # rosbag2_py Writer/Reader, rclpy subs/pubs
└── zenoh-config/                   # Zenoh config (submodule, optional)
    ├── zenoh-router.json5
    └── zenoh-session.json5
```

---

## Quick Start

### Prerequisites

- Docker with `docker compose` (v2)

### 1. Clone

```bash
git clone https://github.com/JetSeaAI/ros2_bag_manager.git
cd ros2_bag_manager
```

> `zenoh-config` is a submodule. If you have it, run:
> ```bash
> git submodule update --init --recursive
> ```
> If not, the image has built-in defaults — no action needed.

### 2. Build

```bash
cd Docker/bag_manager
docker compose build
```

The image includes these message packages by default:
`std_msgs`, `sensor_msgs`, `nav_msgs`, `geometry_msgs`

To add more packages at build time (e.g. custom message types):

```bash
docker compose build --build-arg EXTRA_ROS_PACKAGES="ros-humble-vision-msgs ros-humble-diagnostic-msgs"
```

### 3. Start

```bash
docker compose up -d
```

### 4. Open Browser

| Service         | URL                        |
|-----------------|----------------------------|
| Web UI          | http://localhost:5173      |
| REST API        | http://localhost:8000      |
| Foxglove Bridge | ws://localhost:8765        |

---

## Bag Storage

Bags are stored on the host at `~/ros2_bags/` and mounted into the container at `/root/ros2_bags`.

```
~/ros2_bags/
├── recording_20260408_053713/
│   ├── metadata.yaml
│   └── recording_20260408_053713_0.mcap
└── my_bag/
    ├── metadata.yaml
    └── my_bag_0.mcap
```

---

## Zenoh Integration

The `bag_manager` service uses `rmw_zenoh_cpp` as the RMW implementation.

| Scenario | Setup |
|----------|-------|
| **Standalone** | `zenoh_router` service in `docker-compose.yml` starts its own router on `:7447` |
| **Integrated** (external zenoh router) | Remove the `zenoh_router` service; `bag_manager` connects to the external router via `ZENOH_SESSION_CONFIG_URI` |

The `ZENOH_SESSION_CONFIG_URI` points to `/app/zenoh-config/zenoh-session.json5` which connects to `tcp/localhost:7447`.

---

## API Reference

| Method   | Endpoint                | Description                        |
|----------|-------------------------|------------------------------------|
| `GET`    | `/api/bags`             | List all bags with metadata        |
| `GET`    | `/api/topics`           | List live ROS2 topics              |
| `POST`   | `/api/record/start`     | Start recording selected topics    |
| `POST`   | `/api/record/stop`      | Stop recording and flush bag       |
| `POST`   | `/api/playback/start`   | Start bag playback                 |
| `POST`   | `/api/playback/stop`    | Stop playback                      |
| `POST`   | `/api/trim`             | Trim bag to time range             |
| `DELETE` | `/api/bags/{name}`      | Delete a bag                       |
| `GET`    | `/api/health`           | Health check                       |

---

## Common Commands

```bash
# Start
cd Docker/bag_manager
docker compose up -d

# Stop
docker compose down

# Rebuild after code changes
docker compose up -d --build

# View logs
docker logs bag_manager -f
docker logs bag_manager_zenoh_router -f
```
