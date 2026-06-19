# Spec: Giai đoạn 3 - LiDAR, SLAM & Nav2 (LIVAR-Bot)

## 1. Mục tiêu
Tích hợp cảm biến khoảng cách LiDAR và triển khai chức năng bản đồ hóa (SLAM) cùng tự hành (Nav2) cho robot:
1. Kết nối cảm biến RPLIDAR A1M8 qua cổng USB và xuất dữ liệu quét lên topic `/scan`.
2. Xây dựng bản đồ 2D của phòng bằng package `slam_toolbox` ở chế độ không đồng bộ (async) với độ phân giải tối ưu `0.10m` để tiết kiệm tài nguyên CPU cho Pi 4.
3. Triển khai cấu hình tự điều hướng Nav2 (Navigation2) kết hợp bộ định vị AMCL.
4. Triển khai một Node Giám sát An toàn (`safety_node.py`) bằng Python để dừng khẩn cấp robot khi phát hiện vật cản ở khoảng cách gần (< 30cm) trong vùng quét 90 độ phía trước.

## 2. Công nghệ sử dụng
- **Cảm biến**: RPLIDAR A1M8 (kết nối USB-to-UART).
- **ROS2 Packages**:
  - `sllidar_ros2` (driver chính thức của SLAMTEC cho RPLIDAR).
  - `slam_toolbox` (xây dựng bản đồ).
  - `nav2_bringup` và các plugin liên quan (hệ thống tự hành).
  - `sensor_msgs` (định dạng LaserScan).
  - `geometry_msgs` (định dạng Twist cho vận tốc).

## 3. Bản tin & Giao tiếp (Topics)
- `/scan` (`sensor_msgs/msg/LaserScan`): Dữ liệu quét khoảng cách từ LiDAR.
- `/cmd_vel_raw` (`geometry_msgs/msg/Twist`): Vận tốc mong muốn phát ra từ các bộ điều hướng hoặc điều khiển từ xa.
- `/cmd_vel` (`geometry_msgs/msg/Twist`): Vận tốc thực tế gửi đến động cơ (đã được lọc qua `safety_node` để dừng khẩn cấp khi gặp nguy hiểm).

## 4. Các lệnh thực thi
- **Cài đặt các gói phụ thuộc trên Pi 4**:
  ```bash
  sudo apt-get install ros-jazzy-sllidar-ros2 ros-jazzy-slam-toolbox ros-jazzy-navigation2 ros-jazzy-nav2-bringup
  ```
- **Khởi chạy LiDAR và xem dữ liệu**:
  ```bash
  ros2 launch sllidar_ros2 sllidar_launch.py
  ```
- **Chạy Safety Node (dừng khẩn cấp)**:
  ```bash
  ros2 run livar_bot safety_node
  ```
- **Khởi chạy Launch File tích hợp SLAM & EKF & Odom**:
  ```bash
  ros2 launch livar_bot slam.launch.py
  ```
- **Lưu bản đồ quét được**:
  ```bash
  ros2 run nav2_map_server map_saver_cli -f ~/map
  ```

## 5. Cấu trúc thư mục dự án sau khi thêm Giai đoạn 3
```
livar_bot/
├── config/
│   ├── ekf.yaml
│   ├── mapper_params_online_async.yaml (cấu hình SLAM Toolbox tối ưu)
│   └── nav2_params.yaml (cấu hình Nav2 & AMCL tối ưu cho Pi 4)
├── launch/
│   ├── robot_state_publisher.launch.py
│   ├── odom_imu.launch.py
│   ├── slam.launch.py (khởi động state, odom, lidar và slam)
│   └── nav2.launch.py (khởi động hệ thống dẫn đường với map đã lưu)
├── livar_bot/
│   ├── __init__.py
│   ├── motor_node.py
│   ├── gpio_wrapper.py
│   ├── imu_node.py
│   ├── motor_odom_node.py
│   └── safety_node.py
└── test/
    ├── test_gpio_wrapper.py
    ├── test_motor_node.py
    ├── test_imu_node.py
    ├── test_motor_odom_node.py
    └── test_safety_node.py
```

## 6. Ràng buộc & Tiêu chuẩn
- **Hướng quét cảm biến**: RPLIDAR A1M8 phải được gắn trên robot theo hướng chuẩn (cáp kết nối hướng về phía sau robot hoặc điều chỉnh góc `yaw` trong URDF `laser_joint` nếu xoay hướng khác).
- **Bộ lọc an toàn**: Node `safety_node` là lớp bảo vệ cuối cùng độc lập với Nav2 Costmap. Nó sẽ lọc góc quét từ $-\pi/4$ đến $+\pi/4$ (90 độ phía trước robot).
- **Tối ưu hóa Pi 4**:
  - Độ phân giải bản đồ SLAM đặt thành `0.10m`.
  - Tốc độ cập nhật bản đồ (map update frequency) giảm xuống `0.5 Hz`.

## 7. Tiêu chí thành công
- [ ] Chạy thành công driver RPLIDAR và nhận được dữ liệu `/scan`.
- [ ] Safety Node chặn thành công `/cmd_vel_raw` khi giả lập khoảng cách vật cản < 30cm và ép vận tốc ra `/cmd_vel` về `0`.
- [ ] Gói kiểm thử tự động của Safety Node chạy và pass 100% trên PC.
- [ ] Khởi chạy được `slam_toolbox` qua launch file, tạo ra bản đồ phòng đầy đủ không bị chồng nét.
- [ ] Lưu thành công file bản đồ gồm `map.pgm` và `map.yaml`.
