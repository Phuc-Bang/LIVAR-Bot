# 📄 LIVAR-Bot - Tổng hợp toàn bộ kế hoạch và công nghệ

**Dự án:** LIVAR-Bot (LiDAR and Vision-assisted Autonomous Robot)  
**Phiên bản:** 1.1 (Cập nhật)  
**Ngày:** 2026  

---

## 📌 MỤC LỤC

1. [Tổng quan dự án](#1-tổng-quan-dự-án)
2. [Phần cứng sử dụng](#2-phần-cứng-sử-dụng)
3. [Phần mềm và Công nghệ](#3-phần-mềm-và-công-nghệ)
4. [Kiến trúc hệ thống](#4-kiến-trúc-hệ-thống)
5. [Cấu hình URDF và TF Tree](#5-cấu-hình-urdf-và-tf-tree)
6. [Odometry cho động cơ DC nhỏ](#6-odometry-cho-động-cơ-dc-nhỏ)
7. [Kế hoạch thực hiện chi tiết](#7-kế-hoạch-thực-hiện-chi-tiết)
8. [Tối ưu cho Raspberry Pi 4](#8-tối-ưu-cho-raspberry-pi-4)
9. [Tính toán nguồn điện](#9-tính-toán-nguồn-điện)
10. [Rủi ro và phương án dự phòng](#10-rủi-ro-và-phương-án-dự-phòng)
11. [Tài liệu tham khảo](#11-tài-liệu-tham-khảo)

---

## 1. TỔNG QUAN DỰ ÁN

**LIVAR-Bot** là robot hút bụi thông minh tự hành, kết hợp:
- **LiDAR** để xây dựng bản đồ và định vị (SLAM)
- **Camera USB + AI** để nhận diện và né tránh vật cản
- **IMU** hỗ trợ odometry cho động cơ DC nhỏ không encoder
- **ROS2** làm nền tảng kết nối các module
- **Web App** để điều khiển từ xa (Mobile App là tùy chọn sau)

---

## 2. PHẦN CỨNG SỬ DỤNG

| Thành phần | Sản phẩm | Số lượng | Ghi chú |
| :--- | :--- | :--- | :--- |
| **🧠 Bộ não trung tâm** | Raspberry Pi 4 (8GB RAM) | 1 | Bạn đã có sẵn |
| **📡 Cảm biến LiDAR** | RPLIDAR A1M8 | 1 | Quét 360°, kết nối USB |
| **📷 Camera AI** | Webcam USB (logitech C270 hoặc tương đương) | 1 | Cắm thẳng vào Pi, không cần WiFi |
| **🧭 IMU** | MPU-6050 (GY-521) | 1 | Hỗ trợ odometry + ổn định góc quay |
| **⚡ Mạch động cơ** | L298N | 1 | Điều khiển 2 động cơ DC |
| **🛞 Động cơ** | DC nhỏ giảm tốc (3V–6V hoặc 6V–12V) | 2 | Chọn loại phù hợp với khung xe |
| **🔋 Nguồn Pi** | Power bank 5V/3A (hoặc pin 18650 + mạch hạ áp 5V) | 1 | Cấp riêng cho Pi 4 |
| **🔋 Nguồn động cơ** | Pin 18650 (2–3 cell tùy motor) hoặc pin AA | 1 bộ | Cấp riêng cho L298N + motor |
| **🚗 Khung xe** | Chassis 2 bánh hoặc 4 bánh nhỏ | 1 | Phù hợp motor DC nhỏ |
| **🌡️ Tản nhiệt** | Quạt tản nhiệt + heatsink | 1 bộ | **Bắt buộc** cho Pi 4 khi chạy AI |

> **💡 Lý do đổi ESP32-CAM → Webcam USB:**
> ESP32-CAM stream MJPEG qua WiFi dễ bị trễ, mất frame khi robot di chuyển, và thêm một lớp phức tạp không cần thiết. Webcam USB cắm thẳng vào Pi ổn định hơn, độ trễ thấp hơn, và dễ cấu hình hơn với OpenCV/ROS2 image pipeline.

> **💡 Lý do tách nguồn Pi và Motor:**
> Motor DC nhỏ khi khởi động tạo voltage spike có thể reset Pi. Tách nguồn riêng là biện pháp an toàn quan trọng.

---

## 3. PHẦN MỀM VÀ CÔNG NGHỆ

### 3.1. Hệ điều hành và Nền tảng Robot

| Thành phần | Công nghệ | Phiên bản | Ghi chú |
| :--- | :--- | :--- | :--- |
| **Hệ điều hành** | Ubuntu Server | 24.04 LTS | Nhẹ, tương thích ROS2 |
| **Hệ điều hành robot** | ROS2 | Jazzy Jalisco | LTS đến 2029 |

### 3.2. SLAM, Định vị và Điều hướng

| Thành phần | Công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **SLAM** | slam_toolbox | Công cụ SLAM tiêu chuẩn của Nav2, chế độ async |
| **Định vị lại** | AMCL (Nav2 built-in) | Định vị robot trên bản đồ đã có khi bật lại |
| **Điều hướng** | Navigation2 (Nav2) Stack | Bộ công cụ điều hướng mặc định ROS2 |
| **Phủ kín diện tích** | Coverage Path Planning (plugin Nav2) | Zigzag / Boustrophedon |

> **💡 Tại sao cần AMCL:**
> slam_toolbox rất tốt để xây bản đồ lần đầu. Nhưng khi tắt robot rồi bật lại, nó cần biết mình đang đứng ở đâu trên bản đồ cũ — đó là việc của AMCL (Adaptive Monte Carlo Localization). Thiếu AMCL, robot sẽ không thể làm việc liên tục nhiều phiên.

### 3.3. Thị giác Máy tính và AI

| Thành phần | Công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **Camera** | Webcam USB + `usb_cam` ROS2 node | Publish `/camera/image_raw` |
| **Nhận diện vật thể** | YOLOv11n + Lượng tử hóa INT8 | Mô hình nhẹ nhất, chạy được trên Pi |
| **Xử lý ảnh** | OpenCV + Ultralytics | Python |
| **Dừng khẩn cấp** | LiDAR-based safety zone | **Hàng rào an toàn chính**, YOLO chỉ là phụ trợ |

> **⚠️ Lưu ý quan trọng về YOLO 3–5 FPS:**
> Ở tốc độ robot ~0.3 m/s, khoảng cách giữa 2 frame là ~6–10 cm — đủ để bỏ qua vật cản nhỏ như dây điện. Vì vậy **LiDAR mới là hàng rào an toàn chính**: cấu hình Nav2 để dừng ngay khi có điểm scan trong vùng 30–40 cm phía trước. YOLO chỉ nhận diện loại vật cản (để quyết định né hay chờ).

### 3.4. Odometry và IMU

| Thành phần | Công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **Tích hợp IMU** | `imu_tools` + `robot_localization` (EKF) | Kết hợp IMU + motor speed estimate |
| **IMU driver** | `mpu6050_driver` hoặc tự viết qua I2C | Python + smbus2 |
| **Odometry filter** | `robot_localization` (EKF node) | Fuse /odom + /imu → /odometry/filtered |

### 3.5. Backend Server

| Thành phần | Công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **Ngôn ngữ** | 🐍 **Python** | Lựa chọn chính thức |
| **Framework** | **FastAPI** | Hiện đại, hiệu năng cao, hỗ trợ async |
| **Giao tiếp ROS2** | rosbridge_suite | WebSocket server |
| **Xử lý bất đồng bộ** | asyncio + uvicorn | Tối ưu cho nhiều kết nối |

### 3.6. Giao diện Web Dashboard

| Thành phần | Công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **Frontend** | React 19 | Thư viện UI phổ biến nhất |
| **Hiển thị bản đồ** | roslibjs + Leaflet.js | Đơn giản, tài liệu tốt, không phụ thuộc lib nặng |
| **Kết nối ROS2** | roslibjs (WebSocket) | Kết nối đến rosbridge |
| **Phương án thay thế** | Foxglove Studio (Web) | Dashboard mạnh sẵn có, không cần code frontend |

> **💡 Tại sao không dùng Altara:**
> Altara là thư viện mới, ít người dùng, cộng đồng nhỏ — nếu gặp bug sẽ rất khó tự sửa. roslibjs + Leaflet.js đã được dùng rộng rãi trong cộng đồng ROS2, tài liệu đầy đủ hơn. Foxglove Studio là lựa chọn tốt nếu muốn có dashboard mạnh mà không tốn thời gian viết frontend.

### 3.7. Ứng dụng Mobile (Tùy chọn — Giai đoạn sau)

| Thành phần | Công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **Framework** | Flutter | Viết 1 lần, chạy Android + iOS |
| **Kết nối ROS2** | rosbridge_dart_client | WebSocket client cho Flutter |
| **Phương án thay thế** | Web App trên mobile browser | Không cần build app riêng |

> **💡 Gợi ý:** Web dashboard React trên mobile browser thường đủ dùng cho giai đoạn đầu. Phát triển Flutter app nên để sau khi robot đã ổn định hoàn toàn.

---

## 4. KIẾN TRÚC HỆ THỐNG

```
┌─────────────────────────────────────────────────────────────────┐
│                         ROBOT (Raspberry Pi 4)                  │
│                                                                 │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐      │
│  │ LIDAR Node   │    │ SLAM Toolbox │    │  Nav2 Stack  │      │
│  │ (RPLIDAR)    │───▶│ (Bản đồ hóa) │───▶│ (Điều hướng) │      │
│  └──────────────┘    └──────────────┘    └──────┬───────┘      │
│                                                  │              │
│  ┌──────────────┐    ┌──────────────┐           │              │
│  │ Camera Node  │    │ YOLO Node    │    ┌──────▼───────┐      │
│  │ (USB Webcam) │───▶│ (Nhận diện)  │    │ Fusion Node  │      │
│  └──────────────┘    └──────┬───────┘    │ (Ra QĐ)      │      │
│                              │            └──────┬───────┘      │
│  ┌──────────────┐    ┌──────▼───────┐           │              │
│  │ IMU Node     │    │ EKF Filter   │    ┌──────▼───────┐      │
│  │ (MPU-6050)   │───▶│ (robot_loc.) │    │ Motor Node   │      │
│  └──────────────┘    └──────┬───────┘    │ (L298N)      │      │
│                              │            └──────────────┘      │
│                        /odom/filtered                           │
│                                                                 │
│  ┌──────────────┐    ┌──────────────┐                          │
│  │ rosbridge    │    │ FastAPI      │                          │
│  │ (WebSocket)  │    │ (Backend)    │                          │
│  └──────────────┘    └──────────────┘                          │
└─────────────────────────────────────────────────────────────────┘
         │                              │
    WebSocket                      HTTP / REST
         │                              │
         ▼                              ▼
┌─────────────────┐          ┌─────────────────┐
│  Web Dashboard  │          │  Mobile App     │
│  React 19 +     │          │  Flutter        │
│  roslibjs       │          │  (Tùy chọn)     │
└─────────────────┘          └─────────────────┘
```

---

## 5. CẤU HÌNH URDF VÀ TF TREE

> **⚠️ Đây là phần bắt buộc, không thể bỏ qua.** Nav2 và slam_toolbox cần biết robot trông như thế nào và các cảm biến đặt ở đâu. Thiếu phần này sẽ tốn nhiều ngày debug.

### 5.1. TF Tree cần có

```
map
 └── odom
      └── base_link
           ├── laser_frame       (LiDAR RPLIDAR A1M8)
           ├── camera_link       (Webcam USB)
           └── imu_link          (MPU-6050)
```

Mỗi `link` cần có `transform` (vị trí x,y,z và góc quay) so với `base_link`. Publish bằng `robot_state_publisher` hoặc `static_transform_publisher`.

### 5.2. File URDF tối thiểu

Tạo file `livar_bot.urdf.xacro`:

```xml
<?xml version="1.0"?>
<robot name="livar_bot" xmlns:xacro="http://www.ros.org/wiki/xacro">

  <!-- Base link (tâm robot) -->
  <link name="base_link">
    <visual>
      <geometry>
        <box size="0.20 0.15 0.08"/>  <!-- Đo thực tế robot của bạn (m) -->
      </geometry>
    </visual>
  </link>

  <!-- LiDAR frame — đặt ở giữa, trên đỉnh robot -->
  <joint name="laser_joint" type="fixed">
    <parent link="base_link"/>
    <child link="laser_frame"/>
    <origin xyz="0.0 0.0 0.08" rpy="0 0 0"/>  <!-- z = chiều cao tính từ tâm -->
  </joint>
  <link name="laser_frame"/>

  <!-- Camera frame — phía trước robot -->
  <joint name="camera_joint" type="fixed">
    <parent link="base_link"/>
    <child link="camera_link"/>
    <origin xyz="0.08 0.0 0.05" rpy="0 0 0"/>
  </joint>
  <link name="camera_link"/>

  <!-- IMU frame — gần tâm robot -->
  <joint name="imu_joint" type="fixed">
    <parent link="base_link"/>
    <child link="imu_link"/>
    <origin xyz="0.0 0.0 0.02" rpy="0 0 0"/>
  </joint>
  <link name="imu_link"/>

</robot>
```

> **Lưu ý:** Đo kích thước thực tế của robot và điều chỉnh các giá trị `xyz` cho đúng. Sai kích thước URDF sẽ làm SLAM tính sai costmap.

### 5.3. Launch file cho robot_state_publisher

```python
# launch/robot_state_publisher.launch.py
from launch import LaunchDescription
from launch_ros.actions import Node
import os
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    urdf_file = os.path.join(
        get_package_share_directory('livar_bot'),
        'urdf', 'livar_bot.urdf.xacro'
    )
    return LaunchDescription([
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': open(urdf_file).read()}]
        )
    ])
```

---

## 6. ODOMETRY CHO ĐỘNG CƠ DC NHỎ

Vì dùng **động cơ DC nhỏ không có encoder**, odometry thuần túy từ motor rất kém chính xác. Giải pháp kết hợp IMU:

### 6.1. Phương án: IMU-assisted Odometry (Khuyến nghị)

**Cách hoạt động:**
- Ước tính vận tốc tuyến tính từ PWM duty cycle gửi đến motor (calibrate trước)
- Lấy vận tốc góc (angular velocity) từ IMU MPU-6050 (gyroscope)
- Node `robot_localization` (EKF) kết hợp cả hai → `/odometry/filtered`
- slam_toolbox dùng `/odometry/filtered` thay vì `/odom` thô

**Sơ đồ dữ liệu:**
```
PWM duty cycle ──▶ Ước tính v_linear ──▶ /odom (thô, kém chính xác)
                                              │
MPU-6050 ──────▶ /imu/data ──────────────────┤
                                              ▼
                                    EKF (robot_localization)
                                              │
                                              ▼
                                   /odometry/filtered (chính xác hơn)
```

### 6.2. Node ước tính odometry từ PWM (Python)

```python
#!/usr/bin/env python3
# nodes/motor_odom_node.py
import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
import math, time

class MotorOdomNode(Node):
    def __init__(self):
        super().__init__('motor_odom_node')
        
        # Calibrate: đo tốc độ thực (m/s) ở các mức PWM khác nhau
        # Ví dụ: PWM 50% → 0.15 m/s, PWM 100% → 0.28 m/s
        self.speed_per_pwm = 0.003   # m/s mỗi đơn vị PWM (0–100)
        self.wheel_base = 0.14       # Khoảng cách 2 bánh (m) — đo thực tế
        
        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0
        self.last_time = self.get_clock().now()
        
        self.left_pwm = 0.0
        self.right_pwm = 0.0
        
        self.cmd_sub = self.create_subscription(
            Twist, '/cmd_vel', self.cmd_callback, 10)
        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        self.create_timer(0.05, self.update_odom)  # 20 Hz

    def cmd_callback(self, msg):
        # Chuyển đổi cmd_vel → PWM ước tính
        v = msg.linear.x
        w = msg.angular.z
        self.left_pwm  = (v - w * self.wheel_base / 2) / self.speed_per_pwm
        self.right_pwm = (v + w * self.wheel_base / 2) / self.speed_per_pwm

    def update_odom(self):
        now = self.get_clock().now()
        dt = (now - self.last_time).nanoseconds / 1e9
        self.last_time = now

        v_left  = self.left_pwm  * self.speed_per_pwm
        v_right = self.right_pwm * self.speed_per_pwm
        v = (v_left + v_right) / 2.0
        w = (v_right - v_left) / self.wheel_base

        self.x     += v * math.cos(self.theta) * dt
        self.y     += v * math.sin(self.theta) * dt
        self.theta += w * dt

        odom = Odometry()
        odom.header.stamp = now.to_msg()
        odom.header.frame_id = 'odom'
        odom.child_frame_id  = 'base_link'
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        # Covariance cao vì không có encoder thật
        odom.pose.covariance[0]  = 0.5
        odom.pose.covariance[35] = 0.5
        self.odom_pub.publish(odom)
```

> **Lưu ý calibration:** Trước khi chạy SLAM, đặt robot chạy thẳng 1 mét và điều chỉnh `speed_per_pwm` cho khớp với thực tế. Làm trên sàn phẳng cùng loại mặt sàn sẽ dùng.

### 6.3. Cấu hình EKF (robot_localization)

```yaml
# config/ekf.yaml
ekf_filter_node:
  ros__parameters:
    frequency: 30.0
    sensor_timeout: 0.1
    two_d_mode: true
    odom_frame: odom
    base_link_frame: base_link
    world_frame: odom

    odom0: /odom
    odom0_config: [true,  true,  false,
                   false, false, true,
                   false, false, false,
                   false, false, true,
                   false, false, false]
    odom0_relative: false

    imu0: /imu/data
    imu0_config: [false, false, false,
                  true,  true,  true,
                  false, false, false,
                  true,  true,  true,
                  true,  false, false]
    imu0_differential: false
    imu0_relative: true
```

---

## 7. KẾ HOẠCH THỰC HIỆN CHI TIẾT

### Giai đoạn 1: Nền tảng & ROS2 (2-3 tuần)

| Tuần | Nhiệm vụ | Chi tiết |
| :--- | :--- | :--- |
| **1** | Cài OS và ROS2 | - Cài Ubuntu 24.04 Server lên Pi 4<br>- Cài ROS2 Jazzy<br>- Cấu hình WiFi, SSH<br>- Cài `robot_state_publisher`, `tf2_tools` |
| **2** | Điều khiển động cơ | - Đấu nối L298N với Pi và motor DC nhỏ<br>- **Tách riêng nguồn Pi và nguồn motor**<br>- Viết node ROS2 subscribe `/cmd_vel`<br>- Kiểm tra di chuyển cơ bản bằng teleop |
| **3** | URDF + TF tree | - Đo kích thước robot thực tế<br>- Viết file `livar_bot.urdf.xacro`<br>- Chạy `robot_state_publisher`<br>- Verify TF tree bằng `ros2 run tf2_tools view_frames` |

**Công nghệ:** Ubuntu 24.04, ROS2 Jazzy, L298N, URDF

---

### Giai đoạn 2: IMU + Odometry (2-3 tuần)

| Tuần | Nhiệm vụ | Chi tiết |
| :--- | :--- | :--- |
| **4** | Kết nối MPU-6050 | - Nối MPU-6050 vào Pi qua I2C<br>- Cài `smbus2`: `pip install smbus2`<br>- Viết node đọc gyroscope + accelerometer<br>- Publish `/imu/data` |
| **5** | Odometry node | - Viết `motor_odom_node.py` (xem mục 6.2)<br>- Calibrate tốc độ thực vs PWM<br>- Kiểm tra `/odom` topic |
| **6** | EKF + Fusion | - Cài `robot_localization`<br>- Cấu hình EKF fuse `/odom` + `/imu/data`<br>- Verify `/odometry/filtered` topic<br>- Test robot đi thẳng, đo độ lệch |

**Công nghệ:** MPU-6050, robot_localization (EKF), smbus2

---

### Giai đoạn 3: LiDAR + SLAM (3-4 tuần)

| Tuần | Nhiệm vụ | Chi tiết |
| :--- | :--- | :--- |
| **7** | Kết nối LiDAR | - Cắm RPLIDAR A1M8 qua USB<br>- Cài driver `sllidar_ros2`<br>- Kiểm tra data `/scan` trên RViz2 |
| **8-9** | SLAM + Bản đồ | - Cài `slam_toolbox`<br>- Tạo launch file SLAM (chế độ async)<br>- **Tối ưu:** resolution = 0.10m<br>- Điều khiển thủ công quét bản đồ phòng<br>- Lưu map (`map.pgm` + `map.yaml`) |
| **10** | Điều hướng Nav2 | - Cài Nav2 Stack<br>- Cài AMCL cho localization tái khởi động<br>- Cấu hình safety zone LiDAR (dừng khi < 30 cm)<br>- Kiểm tra robot tự đến điểm chỉ định |
| **11** | Phủ kín diện tích | - Plugin Coverage Path Planner<br>- Hoặc tự viết node Zigzag<br>- Kiểm tra phủ kín toàn bộ phòng |

**Công nghệ:** slam_toolbox (async), Nav2, AMCL

---

### Giai đoạn 4: Thị giác AI (3-4 tuần)

| Tuần | Nhiệm vụ | Chi tiết |
| :--- | :--- | :--- |
| **12** | Kết nối Camera USB | - Cài `usb_cam` ROS2 node<br>- Cấu hình publish `/camera/image_raw`<br>- Kiểm tra stream trên RViz2 |
| **13-14** | Cài đặt YOLO | - Cài Ultralytics: `pip install ultralytics`<br>- Tải YOLOv11n (pre-trained COCO)<br>- **Tối ưu:** Lượng tử hóa INT8<br>- Giảm ảnh xuống 320×320<br>- Đo FPS thực tế (~3–5 FPS) |
| **15** | Tích hợp né tránh | - Viết node `fusion_decision`<br>- **Hàng rào chính: LiDAR** (dừng khi < 30 cm)<br>- YOLO phân loại loại vật cản (để log/báo cáo)<br>- Kiểm thử thực tế với dây điện, giày |

**Công nghệ:** usb_cam, YOLOv11n + INT8, OpenCV

---

### Giai đoạn 5: Web Dashboard (3-4 tuần)

| Tuần | Nhiệm vụ | Chi tiết |
| :--- | :--- | :--- |
| **16-17** | Thiết lập Backend | - Cài `rosbridge_suite`<br>- Chạy `rosbridge_server` (WebSocket)<br>- Xây dựng **FastAPI** (Python) làm backend<br>- API: start/stop, get map, get status |
| **18-19** | Web App | - Frontend: React 19 + roslibjs<br>- Hiển thị bản đồ từ `/map` (Leaflet.js)<br>- Hiển thị camera stream<br>- Joystick điều khiển thủ công<br>- Nút bắt đầu/dừng hút bụi tự động |

**Công nghệ:** Python + FastAPI, rosbridge, React 19, roslibjs, Leaflet.js

---

### Giai đoạn 6: Mobile App (Tùy chọn — sau khi robot ổn định)

| Tuần | Nhiệm vụ | Chi tiết |
| :--- | :--- | :--- |
| **20-21** | Đánh giá | - Nếu Web App trên mobile browser đã đủ → bỏ qua<br>- Nếu cần app riêng → tiến hành Flutter |
| **22-24** | Flutter App | - Cài Flutter SDK<br>- Tạo project, thêm `rosbridge_dart_client`<br>- Port giao diện từ Web App<br>- Kiểm thử trên Android thật |

**Công nghệ:** Flutter, rosbridge_dart_client

---

### 📊 Tổng thời gian

| Giai đoạn | Thời gian | Bắt buộc? |
| :--- | :--- | :--- |
| Giai đoạn 1: Nền tảng + URDF | 2–3 tuần | ✅ Bắt buộc |
| Giai đoạn 2: IMU + Odometry | 2–3 tuần | ✅ Bắt buộc |
| Giai đoạn 3: LiDAR + SLAM + Nav2 | 3–4 tuần | ✅ Bắt buộc |
| Giai đoạn 4: Thị giác AI | 3–4 tuần | ✅ Bắt buộc |
| Giai đoạn 5: Web Dashboard | 3–4 tuần | ✅ Bắt buộc |
| Giai đoạn 6: Mobile App | 4–5 tuần | ⭕ Tùy chọn |
| **Tổng (không Mobile)** | **13–18 tuần (~3–4 tháng)** | |
| **Tổng (có Mobile)** | **17–23 tuần (~4–6 tháng)** | |

---

## 8. TỐI ƯU CHO RASPBERRY PI 4

| Vấn đề | Giải pháp |
| :--- | :--- |
| **SLAM tốn CPU** | - resolution: 0.10m (thay vì 0.05m)<br>- Chế độ `async`<br>- Giảm tần suất update map |
| **YOLO chậm** | - Dùng YOLOv11n (nhẹ nhất)<br>- Lượng tử hóa INT8<br>- Ảnh đầu vào: 320×320<br>- Chỉ xử lý 3–5 FPS, **không cần hơn** |
| **Camera** | - Webcam USB 640×480 @ 30 FPS là đủ<br>- Không cần 1080p |
| **RAM** | 8GB là thoải mái, không lo |
| **Nhiệt độ** | **Bắt buộc** quạt tản nhiệt + heatsink |
| **Tổng CPU dự kiến** | ~65–80% khi chạy full SLAM + YOLO + EKF |

---

## 9. TÍNH TOÁN NGUỒN ĐIỆN

### Mức tiêu thụ ước tính

| Thành phần | Điện áp | Dòng điện | Công suất |
| :--- | :--- | :--- | :--- |
| Raspberry Pi 4 (tải cao) | 5V | ~2.5A | ~12.5W |
| RPLIDAR A1M8 | 5V | ~0.5A | ~2.5W |
| Webcam USB | 5V (qua USB) | ~0.2A | ~1W |
| MPU-6050 | 3.3V | ~3.9mA | ~0.01W |
| 2× Motor DC nhỏ (tải trung bình) | 6V | ~0.3–0.5A mỗi cái | ~3–6W |
| L298N (tổn thất) | | | ~1–2W |
| **Tổng** | | | **~20–24W** |

### Kế hoạch pin

**Nguồn Pi (5V riêng biệt):**
- Power bank 10.000mAh 5V/3A: cung cấp ~3–4 giờ cho Pi + LiDAR + Webcam
- Hoặc: 2× pin 18650 + mạch boost 5V/3A

**Nguồn motor (riêng biệt):**
- Motor DC nhỏ 3–6V: dùng 4× pin AA (6V) hoặc 2× 18650 (7.4V + mạch hạ áp 6V)
- Thời gian: ~2–3 giờ tùy dung lượng

> **⚠️ Bắt buộc tách 2 nguồn:** Motor tạo nhiễu điện và voltage spike khi khởi động có thể làm Pi reset. Dùng tụ lọc 100–1000µF song song với nguồn motor.

---

## 10. RỦI RO VÀ PHƯƠNG ÁN DỰ PHÒNG

| Rủi ro | Phương án dự phòng |
| :--- | :--- |
| **Pi 4 quá tải CPU** | - Chạy YOLO trên laptop trong LAN (rosbridge qua WiFi)<br>- Nâng cấp lên Pi 5 nếu có budget |
| **YOLO FPS < 3** | - Giảm ảnh xuống 240×240<br>- Dùng Coral USB Accelerator (tăng ~10×)<br>- LiDAR vẫn là hàng rào an toàn chính |
| **Odometry drift nhiều** | - Tăng covariance trong EKF (tin LiDAR hơn odometry)<br>- AMCL tự hiệu chỉnh định kỳ dựa trên LiDAR<br>- Thêm encoder đơn giản (hall effect) nếu quá tệ |
| **WiFi không ổn định** | - Dùng Ethernet cho Pi khi phát triển<br>- Giảm resolution video stream |
| **Motor DC nhỏ yếu** | - Kiểm tra torque motor vs trọng lượng robot trước khi mua<br>- Dùng motor có tỉ số giảm tốc cao hơn |
| **AMCL định vị sai** | - Robot cần môi trường có đặc trưng rõ ràng (không phải hành lang trắng dài)<br>- Tăng số particle AMCL khi cần độ chính xác cao hơn |

---

## 11. TÀI LIỆU THAM KHẢO

| Loại | Tài liệu / Link |
| :--- | :--- |
| **Dự án mẫu** | [autonomous-mobile-vacuum-cleaning-robot](https://github.com/dinishsk/autonomous-mobile-vacuum-cleaning-robot) |
| **Dự án mẫu** | [RoboVac-Enhanced-Obstacle-Avoidance](https://github.com/HarithSaraf/RoboVac-Enhanced-Obstacle-Avoidance) |
| **Flutter + ROS2** | [ROS Flutter GUI App](https://github.com/chengyangkj/ROS_Flutter_Gui_App) |
| **Hướng dẫn LiDAR** | [sllidar_ros2](https://github.com/Slamtec/sllidar_ros2) |
| **YOLO trên Pi** | [YOLOv11 + Raspberry Pi](https://docs.ultralytics.com/guides/yolo-with-raspberry-pi/) |
| **robot_localization** | [EKF + IMU ROS2](https://docs.ros.org/en/jazzy/p/robot_localization/) |
| **usb_cam ROS2** | [usb_cam package](https://github.com/ros-drivers/usb_cam) |
| **Foxglove (Dashboard)** | [Foxglove Studio](https://foxglove.dev/) |
| **Nav2 AMCL** | [Nav2 AMCL docs](https://nav2.ros.org/configuration/packages/configuring-amcl.html) |
| **MPU-6050 ROS2** | [mpu6050_driver](https://github.com/ros-drivers/imu_tools) |

---

## ✅ CHỐT CÔNG NGHỆ CUỐI CÙNG (v1.1)

| Hạng mục | Công nghệ | Ghi chú |
| :--- | :--- | :--- |
| **Hệ điều hành** | Ubuntu 24.04 LTS | Chạy trên Pi 4 |
| **Robot OS** | ROS2 Jazzy | LTS đến 2029 |
| **Mô tả robot** | URDF + robot_state_publisher | **Bắt buộc, làm trước** |
| **Camera** | Webcam USB + usb_cam node | Thay thế ESP32-CAM |
| **IMU** | MPU-6050 + EKF | Hỗ trợ odometry cho motor không encoder |
| **Odometry** | PWM-estimate + IMU fusion (EKF) | robot_localization package |
| **SLAM** | slam_toolbox (async) | resolution 0.10m |
| **Định vị tái khởi động** | AMCL | **Bổ sung mới** |
| **Điều hướng** | Nav2 Stack | Safety zone từ LiDAR |
| **AI Nhận diện** | YOLOv11n + INT8 | 3–5 FPS, chỉ là phụ trợ |
| **Ngôn ngữ Backend** | 🐍 Python | Chốt |
| **Backend Framework** | FastAPI | Chốt |
| **Web Dashboard** | React 19 + roslibjs + Leaflet.js | Thay Altara |
| **Mobile App** | Flutter | ⭕ Tùy chọn — làm sau |

---

**📌 Thứ tự ưu tiên khi bắt đầu:**

1. Cài OS + ROS2 + kiểm tra motor chạy được
2. Làm URDF + TF tree — đừng bỏ qua bước này
3. Kết nối IMU + calibrate odometry
4. SLAM + Nav2 + AMCL
5. Camera + YOLO
6. Web Dashboard

**🚀 Chúc bạn thành công với LIVAR-Bot!**
