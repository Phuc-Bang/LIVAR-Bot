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

## Đấu nối (Cấu hình tự động nhận diện chip trong `src/main.cpp`)

> ⚠️ **Đặc biệt lưu ý với ESP32-S3 N16R8:** Dòng chip S3 N16R8 sử dụng bộ nhớ Octal PSRAM tốc độ cao, do đó các chân từ **GPIO 26 đến GPIO 37** được đấu nối trực tiếp bên trong mạch và **bị cấm sử dụng (reserved)**. Nếu bạn cố tình dùng các chân này (ví dụ như chân `IN1`, `IN2` hay `ENB` của bản WROOM cũ), ESP32-S3 sẽ bị lỗi truy cập bộ nhớ và rơi vào vòng lặp khởi động lại liên tục (boot loop)!

| Chức năng | ESP32 WROOM | ESP32-S3 N16R8 | Nối tới thiết bị |
|---|---|---|---|
| **ENA** (PWM Trái) | 25 | **4** | L298N ENA (điều khiển tốc độ động cơ Trái) |
| **IN1** | 26 | **5** | L298N IN1 (hướng quay động cơ Trái) |
| **IN2** | 27 | **6** | L298N IN2 (hướng quay động cơ Trái) |
| **ENB** (PWM Phải) | 33 | **7** | L298N ENB (điều khiển tốc độ động cơ Phải) |
| **IN3** | 14 | **15** | L298N IN3 (hướng quay động cơ Phải) |
| **IN4** | 12 | **16** | L298N IN4 (hướng quay động cơ Phải) |
| **SDA** (I2C) | 21 | **17** | MPU-6050 SDA (Dữ liệu IMU) |
| **SCL** (I2C) | 22 | **18** | MPU-6050 SCL (Xung nhịp IMU) |
| **GND** | GND | GND | Nối chung mass toàn bộ hệ thống (ESP32, L298N, MPU-6050, PIN) |

> ⚠️ **Nguồn motor tách riêng Pi** (L298N +12V riêng, không lấy từ Pi) — voltage spike
> khi motor khởi động có thể reset Pi. 4 motor song song kéo dòng lớn → kiểm tra nhiệt L298N.

### Checklist trước khi cấp điện lần đầu (tránh chập/cháy)

Làm đúng thứ tự — mỗi bước xác nhận xong mới sang bước sau:

1. **Chưa cắm nguồn L298N.** Chỉ cắm USB ESP32 (nạp code) trước.
2. **Đối chiếu chân thật với bảng trên** bằng đồng hồ đo thông mạch (continuity), không đoán
   theo màu dây — dây có thể đã bị đấu nhầm từ trước. Đặc biệt xác nhận ENA/ENB đi đúng
   PWM (25/33), không lẫn với IN1-4.
3. **GND chung bắt buộc**: nối GND của ESP32, L298N, MPU-6050, và nguồn +12V motor vào
   cùng một điểm mass. Thiếu bước này → I2C đọc rác hoặc PWM không ổn định, khó debug vì
   không báo lỗi rõ ràng.
4. **Nhấc bánh xe khỏi mặt đất** (kê xe lên) trước khi test motor lần đầu — nếu đấu sai
   chiều/kênh, xe sẽ lao thay vì bạn kiểm soát được.
5. **Cấp nguồn L298N riêng**, đo điện áp ra ở ENA/ENB bằng đồng hồ trước khi nạp firmware
   thật — đảm bảo không có chập giữa +12V và GND.
6. Nạp firmware, xác nhận LED onboard **tắt hẳn** (không nhấp nháy) sau ~vài giây — nghĩa
   là đã kết nối agent thành công (xem mục "Khởi tạo micro-ROS" bên dưới). Nếu LED nhấp
   nháy mãi, kiểm tra cổng USB/`micro_ros_agent` trước khi nghi ngờ phần cứng motor.
7. Test từng bánh riêng lẻ trước (gửi `/cmd_vel` với `angular.z` nhỏ để chỉ 1 bên quay),
   thay vì `linear.x` cả 2 bên cùng lúc — dễ phát hiện bên nào đấu sai chiều/kênh hơn.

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

## Watchdog cmd_vel

Nếu không nhận `/cmd_vel` mới quá `CMD_VEL_TIMEOUT_MS` (mặc định 500ms) — agent chết, cáp
USB rớt, Pi treo... — ESP32 tự ép `v=w=0` và dừng motor ngay trong `timerCallback`, không
chờ `safety_node` (chuỗi ROS lúc đó đã đứt). Xem `CMD_VEL_TIMEOUT_MS` trong khối CONFIG.

## Khởi tạo micro-ROS khi agent chưa sẵn sàng

`setup()` retry `initMicroRos()` mỗi 300ms (LED onboard nhấp nháy) cho tới khi kết nối
được agent, thay vì treo cứng — vì thứ tự khởi động thực tế thường là ESP32 boot xong
trước khi bạn kịp chạy `micro_ros_agent` trên Pi. Không cần rút/cắm lại ESP32 sau khi
agent lên; nó tự bắt kết nối.

## Việc còn để mở / cải tiến
- **Calibrate:** đo tốc độ thực ở PWM 100% để chỉnh `MAX_SPEED`; hiệu chỉnh bias gyro MPU-6050.
- **Encoder (nếu gắn):** thêm đọc encoder → thay ước lượng PWM bằng odom thật (giảm covariance).
