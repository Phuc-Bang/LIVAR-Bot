# LIVAR-Bot — Claude Project Instructions

**Đề tài:** Nghiên cứu và triển khai hệ thống định vị và điều hướng cho robot di động sử dụng LiDAR (SLAM-ROS2)  
**Stack:** Python 3.12 · ROS2 Jazzy · FastAPI · slam_toolbox · Nav2 · RPLIDAR A1M8 · Raspberry Pi 4

---

## Phần cứng & Kết nối

| | |
|---|---|
| **Pi IP** | `192.168.1.73` |
| **SSH** | `ssh ubuntu@192.168.1.73` (SSH key, không cần password) |
| **LiDAR** | `/dev/ttyUSB0` (CP210x UART, baudrate 115200) |
| **I2C** | `/dev/i2c-1` (MPU-6050 IMU) |
| **OS Pi** | Ubuntu Server 24.04 LTS |
| **ROS2** | Jazzy Jalisco (workspace: `~/ros2_ws`) |

---

## Kiến trúc Hệ thống

```
/scan (LiDAR) ──► slam_toolbox ──► /map
                ──► safety_node ──┐
                                  ▼
/cmd_vel_raw ──► fusion_decision_node ──► /cmd_vel ──► motor_node ──► GPIO/L298N
                        ▲
/yolo_detections (YOLO) ┘

/imu/data ──┐
/odom ──────┼──► EKF (robot_localization) ──► /odometry/filtered ──► slam_toolbox / Nav2
```

**Topic flow chính:**
- `/scan` → `safety_node` → `/cmd_vel`  (hàng rào cứng LiDAR)
- `/scan` + `/yolo_detections` → `fusion_decision_node` → `/cmd_vel`  (hàng rào lai)
- `/map` + `/odometry/filtered` → Nav2 → `/cmd_vel_raw`  (điều hướng tự động)
- `/map` + telemetry → `web_node` (FastAPI + WebSocket) → React Dashboard

---

## Build & Test

```bash
# Build trên Pi
ssh ubuntu@192.168.1.73 "cd ~/ros2_ws && colcon build --packages-select livar_bot"
ssh ubuntu@192.168.1.73 "cd ~/ros2_ws && source install/setup.bash"

# Test unit (chạy trên Windows - không cần ROS2)
cd src/livar_bot
python -m pytest test/ -v

# Chạy SLAM
ssh ubuntu@192.168.1.73 "source /opt/ros/jazzy/setup.bash && source ~/ros2_ws/install/setup.bash && ros2 launch livar_bot slam.launch.py"

# Web Dashboard (mock mode - Windows)
python src/livar_bot/livar_bot/web_node.py
# Truy cập: http://localhost:8000
```

---

## Conventions của Codebase

### Mock Pattern (BẮT BUỘC tuân theo)
Mọi node phải hỗ trợ mock để chạy test trên Windows không có ROS2:
```python
# Cách đúng — xem imu_node.py, motor_node.py, yolo_node.py
class MyNode(Node):
    def __init__(self, use_mock: bool = True):
        self.declare_parameter('use_mock', use_mock)
        self.use_mock = self.get_parameter('use_mock').value
```

### Test Pattern (BẮT BUỘC tuân theo)
Test mock `rclpy` và messages qua `sys.modules` trước khi import node:
```python
# Xem test_safety_node.py làm mẫu chuẩn
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
# ... rồi mới import node
from livar_bot.safety_node import SafetyNode
```

### Parameter Declaration
Dùng `declare_parameter` + `get_parameter` — không dùng hardcode hằng số trong `__init__`.

### Threading Safety (`web_node.py`)
Mọi access vào `latest_telemetry` phải qua `telemetry_lock`:
```python
with telemetry_lock:
    latest_telemetry["key"] = value
```

---

## Skills Áp dụng theo Nhiệm vụ

### Khi viết/sửa ROS2 nodes (Python)
→ **ECC: `python-patterns`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/python-patterns/SKILL.md`  
Áp dụng cho: `motor_node.py`, `imu_node.py`, `safety_node.py`, `fusion_decision_node.py`, `motor_odom_node.py`

### Khi viết/sửa test
→ **ECC: `python-testing`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/python-testing/SKILL.md`  
Áp dụng cho: `test/test_*.py` — pytest + sys.modules mock pattern

### Khi viết/sửa FastAPI backend (`web_node.py`)
→ **ECC: `fastapi-patterns`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/fastapi-patterns/SKILL.md`  
Áp dụng cho: WebSocket broadcast, MJPEG stream, async/threading, startup events

### Khi debug node bị lỗi trên Pi
→ **`systematic-debugging`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/systematic-debugging/SKILL.md`  
Áp dụng khi: node crash, TF tree sai, topic không publish, lifecycle state lỗi

### Khi verify thay đổi đã deploy lên Pi
→ **`verification-loop`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/verification-loop/SKILL.md`  
Áp dụng sau: `colcon build` + `ros2 launch` để xác nhận node chạy đúng

### Khi làm React Dashboard (`web/`)
→ **`taste-skill`** + **`ui-ux-pro-max`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/taste-skill/SKILL.md`  
Áp dụng cho: MapView, CameraView, TelemetryPanel, VirtualJoystick

### Khi audit / review toàn bộ code
→ **`improve`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/improve/SKILL.md`  
Áp dụng khi: cần checklist cải tiến trước khi nộp đề tài

### Khi plan feature mới (Nav2, AMCL, Coverage)
→ **Agent Skills: `plan` → `build` → `test`**  
Invoke: `file:///C:/Users/nguye/.claude/skills/using-agent-skills/SKILL.md`

---

## Ưu tiên Phát triển (theo đề tài)

```
1. SLAM (slam_toolbox) ✅ đang chạy
2. AMCL (định vị tái khởi động)         ← TIẾP THEO
3. Nav2 (điều hướng tự động)            ← QUAN TRỌNG NHẤT
4. Motor node (GPIO thật)               ← Cần phần cứng
5. IMU + EKF (odometry fusion)          ← Cần phần cứng
6. YOLO / Web Dashboard                 ← Thứ yếu với đề tài
```

**Trọng tâm đề tài:** Map quality, localization accuracy, navigation reliability — KHÔNG phải YOLO hay UI.

---

## Lưu ý Quan trọng

- **Không crash Pi:** Không chạy scripts đọc raw serial từ LiDAR thủ công — dùng `sllidar_ros2` driver
- **lifecycle node:** `async_slam_toolbox_node` cần `configure` + `activate` hoặc thêm `lifecycle_manager` vào launch file
- **frame_id mismatch:** LiDAR publish `frame_id: laser` (sllidar default), URDF dùng `laser_frame` — cần sync
- **odom TF:** Khi chưa có motor thật, dùng `static_transform_publisher odom → base_link` để test SLAM
- **Power:** LiDAR + Pi cần nguồn tách biệt — motor DC gây voltage spike reset Pi
