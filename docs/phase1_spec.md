# Tài liệu Đặc tả: Giai đoạn 1 - Nền tảng & ROS2 (LIVAR-Bot)

## 1. Mục tiêu
Thiết lập nền tảng phần mềm cơ bản cho **LIVAR-Bot**. Giai đoạn này tập trung vào:
1. Tạo cấu trúc gói (package) ROS2 lõi (`livar_bot`).
2. Triển khai Node Điều khiển Động cơ (Motor Control Node) đăng ký nhận dữ liệu từ topic `/cmd_vel` và điều khiển mạch cầu L298N qua các chân GPIO.
3. Định nghĩa mô hình mô tả robot URDF (`livar_bot.urdf.xacro`) và khởi chạy node `robot_state_publisher` để thiết lập cây TF (TF Tree).

## 2. Công nghệ sử dụng
- **Hệ điều hành**: Ubuntu 24.04 LTS (chạy trên Raspberry Pi 4)
- **Robot Middleware**: ROS2 Jazzy Jalisco
- **Ngôn ngữ lập trình**: Python 3.12 (cho các node ROS2)
- **Thư viện phụ thuộc**:
  - `rclpy` (Thư viện client ROS2 cho Python)
  - `gpiozero` hoặc `gpiod` (để điều khiển chân GPIO trên Ubuntu 24.04)
- **Mô tả Robot**: URDF, Xacro

## 3. Các lệnh thực thi
- **Tạo Gói (Package)**:
  ```bash
  ros2 pkg create --build-type ament_python livar_bot --dependencies rclpy geometry_msgs std_msgs nav_msgs
  ```
- **Build Gói**:
  ```bash
  colcon build --packages-select livar_bot
  ```
- **Source Workspace**:
  ```powershell
  # Windows Powershell
  install/setup.ps1
  # Linux Bash (trên Raspberry Pi)
  source install/setup.bash
  ```
- **Chạy Motor Node**:
  ```bash
  ros2 run livar_bot motor_node
  ```
- **Khởi chạy file Launch**:
  ```bash
  ros2 launch livar_bot robot_state_publisher.launch.py
  ```
- **Chạy kiểm thử (colcon)**:
  ```bash
  colcon test --packages-select livar_bot
  ```

## 4. Cấu trúc dự án
```
livar_bot/
├── CMakeLists.txt (nếu dùng C++ hoặc lai C++/Python)
├── package.xml
├── setup.py
├── setup.cfg
├── livar_bot/
│   ├── __init__.py
│   ├── motor_node.py
│   └── gpio_wrapper.py
├── launch/
│   └── robot_state_publisher.launch.py
├── urdf/
│   └── livar_bot.urdf.xacro
├── config/
│   └── (các tệp cấu hình trong tương lai)
└── test/
    ├── test_gpio_wrapper.py
    └── test_motor_node.py
```

## 5. Quy chuẩn viết code (Code Style)
- **Python**: Tuân thủ chuẩn PEP 8, có chú thích kiểu dữ liệu (type hints) rõ ràng.
- **ROS2 Nodes**: Tuân thủ các quy ước viết code Python tiêu chuẩn của ROS2.
- **GPIO Wrapper**: Sử dụng một lớp phần cứng ảo (Hardware Abstraction Layer - HAL) cho GPIO để cho phép chạy và kiểm thử trên môi trường Windows (không có board Pi thực tế).
- **Ví dụ code mẫu**:
  ```python
  class GPIOWrapper:
      def __init__(self, use_mock: bool = False):
          self.use_mock = use_mock
          if not self.use_mock:
              import gpiozero
              self.gpiozero = gpiozero
          else:
              self.gpiozero = None

      def set_pwm(self, pin: int, value: float) -> None:
          """value: 0.0 (dừng) đến 1.0 (tốc độ tối đa)"""
          if self.use_mock:
              print(f"[MOCK GPIO] Set PWM trên chân {pin} thành {value:.2f}")
          else:
              # triển khai thực tế bằng gpiozero
              pass
  ```

## 6. Chiến lược kiểm thử (Testing)
- **Framework**: Tích hợp `pytest` vào trình chạy kiểm thử colcon của ROS2.
- **Giả lập (Mocking)**: Giả lập trạng thái đầu ra của các chân GPIO vật lý để xác nhận lệnh vận tốc điều khiển động cơ đã được chuyển dịch chính xác sang xung PWM và tín hiệu Hướng (Direction).
- **Các ca kiểm thử**:
  - `test_gpio_wrapper.py`: Xác nhận lớp wrapper chuyển đổi chính xác các lệnh động cơ trừu tượng (như tốc độ, hướng) thành trạng thái các chân GPIO vật lý.
  - `test_motor_node.py`: Publish bản tin `/cmd_vel` tới node giả lập và kiểm tra xem node có gọi hàm trong GPIO wrapper với giá trị tương ứng hay không.

## 7. Ràng buộc & Biên giới (Boundaries)
- **Luôn thực hiện**:
  - Tách riêng tệp logic điều khiển GPIO và logic ROS2 để có thể chạy thử cục bộ trên máy tính lập trình.
  - Kiểm tra xem ROS2 đã được cài đặt và thiết lập môi trường trước khi build.
  - Chuẩn hóa hệ tọa độ theo tiêu chuẩn ROS REP-103/REP-105 (X: tiến, Y: trái, Z: lên).
- **Cần hỏi ý kiến trước**:
  - Sửa đổi các thư viện phụ thuộc lõi trong `package.xml`.
  - Thay đổi cấu hình gán chân GPIO cho mạch L298N.
- **Không bao giờ làm**:
  - Ghi cứng số chân GPIO vật lý trong code logic node ROS2 (hãy lưu chúng trong file config hoặc ROS2 parameters).
  - Import trực tiếp các thư viện đặc thù của Raspberry Pi (như `RPi.GPIO` hoặc `gpiozero`) mà không có cơ chế Mock dự phòng khi chạy thử trên PC.

## 8. Tiêu chí thành công
- [ ] Gói ROS2 `livar_bot` được build thành công bằng lệnh `colcon build`.
- [ ] Motor node đăng ký nhận kênh `/cmd_vel` thành công và chuyển đổi vận tốc tuyến tính/góc quay sang PWM & Hướng cho cả bánh trái và bánh phải.
- [ ] Toàn bộ các ca kiểm thử giả lập cho motor node vượt qua thành công trên PC lập trình cục bộ.
- [ ] Tệp URDF `livar_bot.urdf.xacro` định nghĩa đủ các hệ tọa độ: `base_link`, `laser_frame`, `camera_link`, `imu_link`.
- [ ] File launch khởi chạy thành công `robot_state_publisher` và quảng bá các liên kết tĩnh tĩnh (transforms).
- [ ] Cây TF được kiểm tra thành công bằng `tf2_tools` hiển thị đúng cấu trúc liên kết: map -> odom -> base_link -> laser_frame / camera_link / imu_link.

## 9. Câu hỏi cần giải đáp
- Số chân GPIO thực tế được đấu nối cho ENA, ENB, IN1, IN2, IN3, IN4 là gì?
- Khoảng cách trục bánh xe (wheelbase) và bán kính bánh xe thực tế của robot là bao nhiêu? (Cần thiết cho URDF và tính toán động học)
- Bạn có muốn tạo một tệp launch khởi chạy chung cả node động cơ và node robot state publisher cùng lúc không?
