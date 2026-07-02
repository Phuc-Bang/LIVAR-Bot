# LIVAR-Bot — Claude Project Instructions

**Đề tài:** Nghiên cứu và triển khai hệ thống định vị và điều hướng cho robot di động sử dụng LiDAR (SLAM-ROS2)  
**Stack:** Python 3.12 · ROS2 Jazzy · FastAPI · slam_toolbox · Nav2 · micro-ROS · ESP32 · RPLIDAR A1M8 · Raspberry Pi 4

> **Mục tiêu người dùng:** đưa xe vào phòng lạ → **tự đi quét & lưu map** → **click bất kỳ đâu trên dashboard → xe tự tới**, kèm **hiển thị vị trí robot real-time**.

---

## Phần cứng & Kết nối

| | |
|---|---|
| **Pi IP / Hostname** | `livar-bot.local` (IP động) |
| **SSH** | `ssh ubuntu@livar-bot.local` (SSH key, không cần password) |
| **LiDAR** | `/dev/ttyUSB0` (CP210x UART, baudrate 115200) — RPLIDAR A1M8 |
| **ESP32** | `/dev/ttyUSB1` (hoặc `/dev/ttyACM0`) — micro-ROS base controller qua USB serial |
| **Động cơ** | **4× TT vàng giảm tốc, KHÔNG encoder** · L298N 2 kênh (trái‖A, phải‖B) → differential drive |
| **IMU** | MPU-6050 nối **I2C của ESP32** (không phải I2C Pi) |
| **OS Pi** | Ubuntu Server 24.04 LTS |
| **ROS2** | Jazzy Jalisco (workspace: `~/ros2_ws`) |

> ⚠️ **Điều khiển motor = firmware ESP32** (`firmware/esp32_base_controller/`), KHÔNG dùng Pi GPIO `motor_node.py` nữa (đã deprecate, giữ làm fallback). Sửa điều khiển motor → sửa firmware ESP32.
> ⚠️ **Nguồn motor tách riêng Pi** — voltage spike reset Pi. 4 motor song song kéo dòng lớn, kiểm tra nhiệt L298N.

---

## Kiến trúc Hệ thống

```
                         ┌──────── Raspberry Pi 4 (ROS2 Jazzy) ────────┐
/scan (RPLIDAR) ──USB──► sllidar_ros2 ──► slam_toolbox ──► /map        │
                         │      Nav2 / m-explore ──► /cmd_vel_raw       │
/cmd_vel_raw ──► safety_node ──► /cmd_vel ──────────┐                  │
                         │  micro_ros_agent ◄──USB──┼──► EKF ──► /odometry/filtered ──► TF odom→base_footprint
                         │  web_node (FastAPI+WS) ──► React Dashboard   │
                         └──────────────────────────┼───────────────────┘
                                                     │ micro-ROS (serial)
   MPU-6050 ──I2C──► ┌──── ESP32 base controller ───┴───┐
                     │ sub /cmd_vel → L298N (4 motor)    │
                     │ pub /odom (covariance cao) + /imu/data │
                     └───────────────────────────────────┘
```

**Topic flow chính:**
- `/scan` → `safety_node` → `/cmd_vel` → **ESP32** → L298N  (hàng rào cứng LiDAR)
- ESP32 → `/odom` + `/imu/data` → EKF → `/odometry/filtered` + TF `odom→base_footprint`
- `/map` + `/odometry/filtered` → Nav2 → `/cmd_vel_raw` → safety_node → `/cmd_vel`  (điều hướng tự động)
- `/map` + `/scan` (m-explore) → `navigate_to_pose` → Nav2  (tự khám phá frontier)
- `/map` + TF `map→base_footprint` → `web_node` (WebSocket) → React Dashboard (map + chấm robot + click đặt đích)

> **Cầm tay (Mức 1):** không có ESP32/odom bánh xe → dùng `static_transform_publisher odom→base_footprint`, slam_toolbox tự scan-matching ra `map→odom`.
> **YOLO/fusion_decision:** thứ yếu, chỉ bật khi cần né vật cản ngữ nghĩa; lõi đề tài là SLAM/Nav2.

---

## Build & Test

```bash
# Build trên Pi
ssh ubuntu@livar-bot.local "cd ~/ros2_ws && colcon build --packages-select livar_bot"
ssh ubuntu@livar-bot.local "cd ~/ros2_ws && source install/setup.bash"

# Test unit (chạy trên Windows - không cần ROS2)
cd src/livar_bot
python -m pytest test/ -v

# Web Dashboard (mock mode - Windows)
python src/livar_bot/livar_bot/web_node.py
# Truy cập: http://localhost:8000
```

---

## 2 Mức Test & Launch Files

| Launch | Mức | Nội dung |
|---|---|---|
| `handheld_slam.launch.py` | **1 — Cầm tay** | sllidar + static odom + slam_toolbox + web (KHÔNG motor/EKF) |
| `car_slam.launch.py` | **2a/2b — Trên xe** | sllidar + `micro_ros_agent`(ESP32) + EKF + slam + web · cờ `explore:=true` |
| `nav2.launch.py` | 2b/2c | planner/controller/bt_navigator + lifecycle |
| `localization.launch.py` | 2c | map_server + AMCL + relocalization |
| `navigation.launch.py` | **2c — Click-to-go** | gộp localization + nav2 + web (1 lệnh) |

```bash
# MỨC 1 — cầm tay dựng map (làm trước, không cần motor)
ros2 launch livar_bot handheld_slam.launch.py
mkdir -p ~/maps && ros2 run nav2_map_server map_saver_cli -f ~/maps/phong1

# MỨC 2a — lên xe, lái tay quét (ESP32 cổng thật, kiểm tra bằng ls /dev/ttyUSB*)
ros2 launch livar_bot car_slam.launch.py esp32_dev:=/dev/ttyUSB1

# MỨC 2b — tự khám phá (cần m-explore + Nav2 chạy song song)
ros2 launch livar_bot car_slam.launch.py explore:=true       # terminal 1
ros2 launch livar_bot nav2.launch.py                          # terminal 2

# MỨC 2c — điều hướng click-to-goal trên map đã lưu
ros2 launch livar_bot navigation.launch.py map:=$HOME/maps/phong1.yaml use_ekf:=true
```

> Chi tiết + acceptance criteria: `docs/phase_hardware_slam.md`. Áp dụng công cụ từ dự án tham khảo `oomwoo/`.

---

## Cài Phụ thuộc trên Pi (một lần)

**micro-ROS Agent** (cầu nối ESP32 ↔ ROS2):
```bash
# Cách A: thử apt (nếu có)
sudo apt install ros-jazzy-micro-ros-agent
# Cách B (khuyến nghị, luôn chạy): build từ nguồn
cd ~/ros2_ws/src && git clone -b jazzy https://github.com/micro-ROS/micro_ros_setup.git
cd ~/ros2_ws && source /opt/ros/jazzy/setup.bash
sudo apt update && rosdep update && rosdep install --from-paths src --ignore-src -y
colcon build --packages-select micro_ros_setup && source install/local_setup.bash
ros2 run micro_ros_setup create_agent_ws.sh && ros2 run micro_ros_setup build_agent.sh
source install/local_setup.bash
# Chạy agent (cổng ESP32 thật, thường ttyUSB1):
ros2 run micro_ros_agent micro_ros_agent serial --dev /dev/ttyUSB1 -b 115200
```

**m-explore-ros2 (kaiaai fork)** — tự khám phá frontier (chỉ cần cho Mức 2b):
```bash
cd ~/ros2_ws/src && git clone https://github.com/kaiaai/m-explore-ros2.git
cd ~/ros2_ws && rosdep install --from-paths src --ignore-src -y
colcon build --packages-select explore_lite && source install/setup.bash
ros2 pkg executables explore_lite     # kiểm tra: explore_lite explore
```

**Firmware ESP32:** nạp bằng PlatformIO — xem `firmware/esp32_base_controller/README.md` (nhớ chỉnh chân GPIO + calibrate `MAX_SPEED`).

> **Cổng ESP32 hay đổi tên với LiDAR** → nên tạo udev rule đặt tên cố định (`/dev/ttyUSB_esp32`). Kiểm tra cổng: rút ESP32 → `ls /dev/ttyUSB* /dev/ttyACM*` → cắm lại xem cổng nào mới.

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
Áp dụng cho: `safety_node.py`, `fusion_decision_node.py`, `relocalization_node.py`, `explorer_node.py` (motor/imu/odom đã chuyển sang firmware ESP32)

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
1. Mức 1 — Cầm tay: SLAM + hiển thị real-time + lưu map  ✅ launch xong, LÀM TRƯỚC
2. Firmware ESP32 micro-ROS (motor+IMU+odom)             ← phần mới cốt lõi, cần phần cứng
3. Mức 2a — Lên xe: EKF + lái tay quét                   ← cần ESP32 + MPU-6050
4. Mức 2b — Tự khám phá (m-explore-ros2)                 ← cần Nav2 chạy
5. Mức 2c — Nav2 + AMCL click-to-goal                    ← ĐÍCH CUỐI (web đã sẵn)
6. YOLO / fusion_decision                                ← thứ yếu với đề tài
```

**Trọng tâm đề tài:** Map quality, localization accuracy, navigation reliability — KHÔNG phải YOLO hay UI.
**Web dashboard (real-time pose + click-to-navigate) đã hoàn chỉnh** — `web_node.py` + `MapView.jsx` + `App.jsx`.

---

## Lưu ý Quan trọng

- **Không crash Pi:** Không chạy scripts đọc raw serial từ LiDAR thủ công — dùng `sllidar_ros2` driver
- **lifecycle node:** `async_slam_toolbox_node` cần `configure` + `activate` hoặc thêm `lifecycle_manager` vào launch file
- **frame_id:** LiDAR publish `laser_frame` (đã set trong launch), URDF dùng `laser_frame` — đã khớp
- **odom TF:** Cầm tay (Mức 1) → `static_transform_publisher odom → base_footprint`; trên xe → EKF publish TF (ESP32 `/odom` + `/imu/data`)
- **Điều khiển motor = ESP32 firmware**, KHÔNG sửa `motor_node.py` (đã deprecate). Xem `firmware/esp32_base_controller/`
- **Cổng thiết bị:** LiDAR `/dev/ttyUSB0`, ESP32 `/dev/ttyUSB1` (dễ tráo tên — nên đặt udev rule cố định)
- **Xung đột `/cmd_vel`:** chuỗi Nav2 → `/cmd_vel_raw` → safety_node → `/cmd_vel` → ESP32 đã đúng (`nav2.launch.py` đã remap `velocity_smoother` → `cmd_vel_raw`, không đẩy thẳng `/cmd_vel`). LƯU Ý: `relocalization_node` cũng publish `/cmd_vel_raw` khi AMCL bị lạc (state RECOVERING), không có cơ chế pause/cancel Nav2 goal lúc đó — 2 publisher có thể xen kẽ lệnh không kiểm soát trên cùng topic khi cả hai active cùng lúc. Cần xử lý trước khi test click-to-go thật (Mức 2c).
- **micro-ROS version:** agent (Pi) ↔ firmware (ESP32) phải cùng distro `jazzy`
- **Power:** LiDAR + Pi cần nguồn tách biệt — motor DC gây voltage spike reset Pi
