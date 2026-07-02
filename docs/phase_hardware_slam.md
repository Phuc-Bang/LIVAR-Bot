# LIVAR-Bot — Spec triển khai: SLAM + Định vị + Điều hướng (phần cứng thật)

> Đề tài: *Nghiên cứu và triển khai hệ thống định vị và điều hướng cho robot di động
> sử dụng LiDAR (SLAM-ROS2)*. Tài liệu này định nghĩa 2 mức test + tiêu chí nghiệm thu
> đo được (mượn format RFC của oomwoo). Áp dụng công cụ oomwoo dùng: `slam_toolbox`,
> `m-explore-ros2` (tự khám phá), Nav2 + AMCL, micro-ROS trên ESP32.

## Mục tiêu người dùng
1. Đưa xe vào **phòng lạ** → xe **tự đi quét & lưu map**.
2. Có map → **click bất kỳ đâu trên dashboard → xe tự tới**.
3. **Hiển thị map + vị trí robot real-time**.

## Kiến trúc topic
```
/cmd_vel (Nav2/teleop) ─► safety_node ─► /cmd_vel ─► ESP32(micro-ROS) ─► L298N ─► 4 motor
/scan (RPLIDAR) ─► slam_toolbox ─► /map          ESP32 ─► /odom + /imu/data ─► EKF ─► /odometry/filtered ─► TF odom→base_footprint
/map + TF map→base_footprint ─► web_node (WS) ─► React dashboard (map + chấm robot + click đặt đích)
```

---

## MỨC 1 — Cầm tay (không cần xe/motor)

**Mục tiêu:** cầm LiDAR đi quanh phòng, map dựng real-time, lưu map.
Không có odom bánh xe → TF tĩnh `odom→base_footprint`, slam_toolbox tự scan-matching ra `map→odom`.

**Chạy:**
```bash
ros2 launch livar_bot handheld_slam.launch.py
# Dashboard: http://<pi>:8000    | RViz2 để đối chiếu
# Lưu map:
mkdir -p ~/maps
ros2 run nav2_map_server map_saver_cli -f ~/maps/phong1
```

**Acceptance criteria (đo được):**
- [ ] `/scan` có dữ liệu (`ros2 topic hz /scan` ~8–10 Hz).
- [ ] TF `map→odom→base_footprint→base_link→laser_frame` đầy đủ (`ros2 run tf2_tools view_frames`).
- [ ] Đi quanh **phòng bất kỳ** → map hiện real-time trên dashboard + RViz2, không vỡ/drift nặng.
- [ ] Chấm vị trí robot trên dashboard di chuyển đúng theo tay cầm.
- [ ] `map_saver_cli` tạo `phong1.pgm` + `phong1.yaml`.

---

## MỨC 2 — Trên xe

### 2a. ESP32 base controller + EKF (lái tay quét)
**Mục tiêu:** xe chạy bằng teleop, map dựng tốt khi di chuyển.

**Chuẩn bị:**
- Nạp firmware ESP32: `firmware/esp32_base_controller/` (xem README firmware).
- Cài `micro_ros_agent` trên Pi.

**Chạy:**
```bash
ros2 launch livar_bot car_slam.launch.py esp32_dev:=/dev/ttyUSB_esp32
# Teleop: web joystick (dashboard) hoặc
ros2 run teleop_twist_keyboard teleop_twist_keyboard   # → /cmd_vel_raw qua safety_node
```
> **Lưu ý topic:** teleop/Nav2 nên publish `/cmd_vel_raw` → `safety_node` → `/cmd_vel` → ESP32.
> web_node đã publish `/cmd_vel_raw`. Nếu dùng teleop_twist_keyboard, remap `cmd_vel:=cmd_vel_raw`.

**Acceptance criteria:**
- [ ] `ros2 topic list` thấy `/odom`, `/imu/data` từ ESP32; `/cmd_vel` điều khiển được motor.
- [ ] `/odometry/filtered` publish, TF `odom→base_footprint` do EKF cung cấp.
- [ ] Lái xe quanh phòng → map không drift nặng; safety_node dừng khi vật cản < 0.30m.

### 2b. Tự khám phá (autonomous mapping)
**Mục tiêu:** xe **tự đi** tới vùng chưa biết đến khi map đầy đủ, tự dừng.

Dùng **`m-explore-ros2` (kaiaai fork)** — cần Nav2 chạy (frontier goal → `navigate_to_pose`).
```bash
# Cài package ngoài (một lần) vào ~/ros2_ws/src rồi colcon build:
#   git clone https://github.com/kaiaai/m-explore-ros2 src/m-explore-ros2
# Terminal 1: SLAM + base + explore
ros2 launch livar_bot car_slam.launch.py explore:=true
# Terminal 2: Nav2 planner/controller (dùng /map của slam_toolbox)
ros2 launch livar_bot nav2.launch.py
```
> `explorer_node.py` (frontier tự viết trong package) là bản học/dự phòng nếu không dùng m-explore.

**Acceptance criteria:**
- [ ] Bật explore → xe tự di chuyển tới frontier, map phủ kín vùng tới được.
- [ ] Hết frontier → xe dừng; lưu map bằng `map_saver_cli`.

### 2c. Điều hướng click-to-goal trên map đã lưu ⭐ đích cuối
**Mục tiêu:** mở map đã lưu → click bất kỳ đâu trên dashboard → xe tự tới, vị trí real-time.

```bash
ros2 launch livar_bot navigation.launch.py map:=$HOME/maps/phong1.yaml use_ekf:=true
```
Dashboard (`http://<pi>:8000`) có 3 nút trên bản đồ:
- 🧭 **Đặt vị trí ban đầu** (Navigation) → click + kéo để báo AMCL biết xe đang ở đâu (như "2D Pose Estimate" của RViz).
- 🎯 **Đặt đích** (Target) → click + kéo chọn hướng → xe tự điều hướng tới.
- 💾 **Lưu Map** (Save) → lưu **trên Pi** `~/maps/<tên>` (`.pgm/.yaml` + `.posegraph` để resume) — dùng ở cả Mức 1/2b.
- ⬇️ **Tải về máy** (Download) → tải bản sao `.zip` (yaml/pgm/posegraph) về **máy tính** qua trình duyệt (endpoint `/api/map/download`). Map robot vẫn đọc từ Pi.
Trạng thái định vị (tracking / recovering / lost) hiện ở panel Telemetry.

**Acceptance criteria:**
- [ ] AMCL định vị đúng xe trên map (global/initial localization khi khởi động).
- [ ] Click 1 điểm → xe tới nơi, sai số < ~0.25m (`nav2_params.yaml` goal tolerance).
- [ ] Chấm vị trí robot bám sát thực tế real-time trên dashboard.
- [ ] Tắt/bật lại xe → AMCL định vị lại đúng (relocalization_node hỗ trợ khi lạc).

---

## Bản đồ launch file

| Launch | Mức | Nội dung |
|---|---|---|
| `handheld_slam.launch.py` | 1 | sllidar + static odom + slam_toolbox + web |
| `car_slam.launch.py` | 2a/2b | sllidar + micro_ros_agent(ESP32) + EKF + slam + web (+explore:=true) |
| `nav2.launch.py` | 2b/2c | planner/controller/bt_navigator + lifecycle |
| `localization.launch.py` | 2c | map_server + AMCL + relocalization |
| `navigation.launch.py` | 2c | gộp localization + nav2 + web (1 lệnh, click-to-go) |

## Phụ thuộc ngoài cần cài trên Pi
- `ros-jazzy-slam-toolbox`, `ros-jazzy-nav2-*`, `ros-jazzy-robot-localization`, `ros-jazzy-micro-ros-agent`
- `sllidar_ros2` (đã có trong `Lidar/`)
- `m-explore-ros2` (kaiaai fork) — clone vào workspace, `colcon build`

## Rủi ro & lưu ý
- **Odom không encoder trôi nhiều** → EKF đặt covariance cao (đã làm), dựa LiDAR/AMCL. Dự phòng: gắn encoder.
- **L298N tải 4 motor song song** → kiểm tra dòng/nhiệt; nguồn motor tách riêng Pi.
- **Xung đột /cmd_vel:** đảm bảo chuỗi Nav2→/cmd_vel_raw→safety_node→/cmd_vel→ESP32 (tránh 2 node cùng publish /cmd_vel).
- **micro-ROS version** agent (Pi) ↔ firmware (ESP32) phải cùng distro (jazzy).
