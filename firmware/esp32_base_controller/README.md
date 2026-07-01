# ESP32 micro-ROS Base Controller — LIVAR-Bot

ESP32 làm **base controller** (theo kiến trúc oomwoo `sw-base-controller`): điều khiển
động cơ qua L298N + đọc MPU-6050, giao tiếp Pi qua **micro-ROS (USB serial)**. Pi lo
LiDAR/SLAM/Nav2.

## Giao diện ROS2

| Hướng | Topic | Kiểu | Ghi chú |
|---|---|---|---|
| Sub | `/cmd_vel` | `geometry_msgs/Twist` | Lệnh tốc độ (đã qua safety_node) → PWM L298N |
| Pub | `/odom` | `nav_msgs/Odometry` | Ước lượng từ cmd, **covariance cao 0.5** (motor TT không encoder) |
| Pub | `/imu/data` | `sensor_msgs/Imu` | Gyro + accel MPU-6050 |

EKF (`robot_localization`) bên Pi fuse `/odom` + `/imu/data` → `/odometry/filtered` + TF `odom→base_footprint`.

## Đấu nối (mặc định trong `src/main.cpp`, sửa cho khớp thực tế)

| ESP32 GPIO | Nối tới | |
|---|---|---|
| 25 | L298N ENA (PWM trái) | 4 motor: trái(trước+sau) song song kênh A |
| 26, 27 | L298N IN1, IN2 | |
| 33 | L298N ENB (PWM phải) | phải(trước+sau) song song kênh B |
| 14, 12 | L298N IN3, IN4 | |
| 21, 22 | MPU-6050 SDA, SCL | I2C |
| GND | GND chung L298N + MPU + ESP32 | **nối chung mass** |

> ⚠️ **Nguồn motor tách riêng Pi** (L298N +12V riêng, không lấy từ Pi) — voltage spike
> khi motor khởi động có thể reset Pi. 4 motor song song kéo dòng lớn → kiểm tra nhiệt L298N.

## Build & nạp (PlatformIO)

```bash
cd firmware/esp32_base_controller
pio run -t upload            # build + flash ESP32
pio device monitor           # xem log
```

## Chạy cùng Pi

```bash
# Trên Pi — micro-ROS agent (khớp board_microros_transport = serial)
ros2 run micro_ros_agent micro_ros_agent serial --dev /dev/ttyUSB_esp32 -b 115200

# Kiểm tra topic ESP32 đã lên
ros2 topic list        # thấy /odom, /imu/data, /cmd_vel
ros2 topic echo /odom

# Toàn hệ thống trên xe (SLAM khi di chuyển)
ros2 launch livar_bot car_slam.launch.py esp32_dev:=/dev/ttyUSB_esp32
```

## Cần cài trước
- **PlatformIO** (VS Code extension hoặc `pip install platformio`).
- Thư viện `micro_ros_platformio` (tự kéo qua `lib_deps`, đúng distro **jazzy**).
- Trên Pi: `micro_ros_agent` (`sudo apt install ros-jazzy-micro-ros-agent` hoặc build từ source).

## Việc còn để mở / cải tiến
- **Watchdog mất kết nối:** nếu agent chết → dừng motor an toàn (hiện chỉ nhấp nháy LED khi init lỗi).
- **Calibrate:** đo tốc độ thực ở PWM 100% để chỉnh `MAX_SPEED`; hiệu chỉnh bias gyro MPU-6050.
- **Encoder (nếu gắn):** thêm đọc encoder → thay ước lượng PWM bằng odom thật (giảm covariance).
