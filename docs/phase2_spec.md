# Spec: Giai đoạn 2 - IMU & Odometry (LIVAR-Bot)

## 1. Mục tiêu
Thiết lập hệ thống ước lượng vị trí (Odometry) cho robot bằng cách kết hợp:
1. Đọc dữ liệu thô từ cảm biến IMU MPU-6050 qua giao tiếp I2C.
2. Ước lượng vận tốc từ tín hiệu điều khiển động cơ (PWM-based Odometry).
3. Sử dụng bộ lọc Kalman mở rộng (EKF) từ package `robot_localization` để hợp nhất dữ liệu từ IMU và Odometry động cơ thành dữ liệu Odometry đã lọc ổn định (`/odometry/filtered`).

## 2. Công nghệ sử dụng
- **Cảm biến**: MPU-6050 (kết nối qua I2C của Raspberry Pi 4).
- **Thư viện Python**: `smbus2` để giao tiếp I2C (hỗ trợ Mock để kiểm thử trên Windows).
- **ROS2 Packages**:
  - `robot_localization` (EKF node để lọc Odometry).
  - `sensor_msgs` (định dạng bản tin IMU).
  - `nav_msgs` (định dạng bản tin Odometry).

## 3. Bản tin & Giao tiếp (Topics)
- `/imu/data` (`sensor_msgs/msg/Imu`): Cung cấp gia tốc tuyến tính và vận tốc góc thô từ MPU-6050.
- `/odom` (`nav_msgs/msg/Odometry`): Odometry thô tính từ vận tốc bánh xe ước lượng qua PWM.
- `/odometry/filtered` (`nav_msgs/msg/Odometry`): Odometry chính xác sau khi được EKF lọc và hợp nhất.

## 4. Các lệnh thực thi
- **Cài đặt thư viện phụ thuộc (trên Pi)**:
  ```bash
  pip install smbus2
  sudo apt-get install ros-jazzy-robot-localization
  ```
- **Chạy IMU Node (giả lập trên PC)**:
  ```bash
  ros2 run livar_bot imu_node --ros-args -p use_mock_i2c:=true
  ```
- **Chạy Motor Odom Node**:
  ```bash
  ros2 run livar_bot motor_odom_node
  ```
- **Khởi chạy EKF và các Node (Launch file)**:
  ```bash
  ros2 launch livar_bot odom_imu.launch.py
  ```

## 5. Cấu trúc thư mục dự án sau khi thêm Giai đoạn 2
```
livar_bot/
├── config/
│   └── ekf.yaml
├── launch/
│   ├── robot_state_publisher.launch.py
│   └── odom_imu.launch.py
├── livar_bot/
│   ├── __init__.py
│   ├── motor_node.py
│   ├── gpio_wrapper.py
│   ├── imu_node.py
│   └── motor_odom_node.py
└── test/
    ├── test_gpio_wrapper.py
    ├── test_motor_node.py
    ├── test_imu_node.py
    └── test_motor_odom_node.py
```

## 6. Ràng buộc & Tiêu chuẩn
- **Hệ tọa độ**: Tuân thủ chuẩn REP-103 (Trục X hướng về phía trước, Y hướng sang trái, Z hướng lên trên).
- **Bắt buộc Mocking**: Cả IMU và Động cơ đều phải có cơ chế Mock để chạy test thành công trên Windows (không có I2C/GPIO vật lý).
- **Tránh trùng lặp TF**: Chỉ có EKF Node (`robot_localization`) được phép publish transform từ `odom` -> `base_link`. Node `motor_odom_node` chỉ publish bản tin `/odom` lên topic mà không phát broadcast TF.

## 7. Tiêu chí thành công
- [ ] Đọc được dữ liệu gia tốc và góc quay từ MPU-6050 và publish thành công lên topic `/imu/data`.
- [ ] Chuyển đổi lệnh điều khiển `/cmd_vel` thành vận tốc bánh xe ước lượng, tích lũy tọa độ x, y, theta và publish lên topic `/odom`.
- [ ] File cấu hình EKF `ekf.yaml` được thiết lập chính xác để đăng ký nhận `/odom` và `/imu/data`.
- [ ] Khởi chạy thành công bộ lọc EKF thông qua Launch file và thu được topic `/odometry/filtered`.
- [ ] Toàn bộ unit test tự động chạy và pass 100% trên PC lập trình.
