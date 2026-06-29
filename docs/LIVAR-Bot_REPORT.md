# 📄 BÁO CÁO TỔNG HỢP DỰ ÁN: LIVAR-Bot
## LiDAR and Vision-assisted Autonomous Robot (Robot Tự Hành Tránh Vật Cản Thông Minh)

**Dự án:** LIVAR-Bot  
**Phiên bản:** 1.0 (Báo cáo Tổng hợp Hệ thống)  
**Thời gian:** 2026  

---

## 📌 MỤC LỤC
1. [Tổng Quan Dự Án & Mục Tiêu](#1-tổng-quan-dự-án--mục-tiêu)
2. [Kiến Trúc Phần Cứng & Đấu Nối Nguồn](#2-kiến-trúc-phần-cứng--đấu-nối-nguồn)
3. [Kiến Trúc Phần Mềm & Hệ Thống ROS2](#3-kiến-trúc-phần-mềm--hệ-thống-ros2)
4. [Cổng Kết Nối Backend (FastAPI API Gateway)](#4-cổng-kết-nối-backend-fastapi-api-gateway)
5. [Giao Diện Điều Khiển (React Web Dashboard)](#5-giao-diện-điều-khiển-react-web-dashboard)
6. [Danh Mục Mã Nguồn Đã Triển Khai](#6-danh-mục-mã-nguồn-đã-triển-khai)
7. [Hướng Dẫn Biên Dịch, Chạy & Kiểm Thử](#7-hướng-dẫn-biên-dịch-chạy--kiểm-thử)
8. [Phân Tích Hiệu Năng, Tối Ưu Hóa & Rủi Ro Dự Phòng](#8-phân-tích-hiệu-năng-tối-ưu-hóa--rủi-ro-dự-phòng)

---

## 1. TỔNG QUAN DỰ ÁN & MỤC TIÊU

**LIVAR-Bot** là một dự án nghiên cứu và phát triển robot hút bụi thông minh tự hành cỡ nhỏ. Robot được trang bị hệ thống cảm biến LiDAR để quét bản đồ 2D (SLAM), định vị và điều hướng tự động, kết hợp với camera nhận diện vật thể bằng AI (YOLO) để phát hiện và né tránh thông minh các vật cản đặc thù trên sàn nhà như dây điện, tất, giày dép, cốc nước.

### Mục tiêu cốt lõi của dự án:
- **Tự động hóa hoàn toàn (Autonomy):** Tự xây dựng bản đồ không gian phòng, xác định vị trí và tự lên kế hoạch đường đi phủ kín diện tích sàn (Coverage Path Planning).
- **Hệ thống tránh vật cản lai (Hybrid Avoidance):** Kết hợp giữa **LiDAR** (dừng khẩn cấp cứng dựa trên khoảng cách hình học) và **Thị giác AI** (nhận diện ngữ nghĩa mềm để giảm tốc độ hoặc dừng tránh các vật cản dễ bị cuốn vào chổi).
- **Điều khiển trực quan (Intuitive UI):** Phát triển một Web Dashboard cao cấp hiển thị telemetry, camera stream thời gian thực tích hợp hộp nhận diện YOLO, bản đồ 2D và joystick ảo điều khiển từ xa.
- **Tối ưu hóa tài nguyên:** Thiết kế hệ thống chạy mượt mà trên bộ xử lý nhúng **Raspberry Pi 4 (8GB RAM)** mà không bị quá nhiệt hay quá tải CPU.

---

## 2. KIẾN TRÚC PHẦN CỨNG & ĐẤU NỐI NGUỒN

### 2.1. Danh sách linh kiện sử dụng

| Thành phần | Sản phẩm thực tế | Số lượng | Vai trò trong hệ thống |
| :--- | :--- | :--- | :--- |
| **🧠 Bộ não trung tâm** | Raspberry Pi 4 (8GB RAM) | 1 | Chạy hệ điều hành Ubuntu Server, ROS2 Jazzy, FastAPI backend gateway và mô hình YOLOv11n INT8 inference. |
| **📡 Cảm biến LiDAR** | RPLIDAR A1M8 | 1 | Quét 360 độ xung quanh robot để tạo luồng dữ liệu khoảng cách `/scan` phục vụ SLAM, định vị AMCL và dừng khẩn cấp. |
| **📷 Cảm biến hình ảnh** | USB Webcam | 1 | Cắm trực tiếp vào cổng USB của Raspberry Pi 4 để cung cấp hình ảnh thô `/camera/image_raw` ổn định với độ trễ thấp. |
| **🧭 Cảm biến IMU** | MPU-6050 (GY-521) | 1 | Giao tiếp qua I2C để thu thập gia tốc và vận tốc góc, hỗ trợ ổn định odometry. |
| **⚡ Mạch cầu điều khiển** | L298N Motor Driver | 1 | Nhận tín hiệu PWM điều chế độ rộng xung và các chân hướng từ Pi để lái hai động cơ DC. |
| **🛞 Động cơ** | Động cơ DC giảm tốc (3V–6V) | 2 | Truyền động cho 2 bánh xe chủ động (không tích hợp sẵn encoder). |
| **🚗 Khung xe** | Chassis robot 2 bánh + 1 bánh dẫn hướng | 1 | Khung nền tảng cơ khí của robot. |
| **🌡️ Hệ thống làm mát** | Quạt tản nhiệt + Heatsink nhôm | 1 bộ | Làm mát cưỡng bức cho chip SoC của Raspberry Pi 4 khi chạy YOLO liên tục. |

### 2.2. Giải pháp đấu nối nguồn điện độc lập

Một trong những rủi ro lớn nhất của robot sử dụng động cơ DC nhỏ là hiện tượng **sụt áp đột ngột (voltage spike)** khi động cơ bắt đầu khởi động hoặc bị kẹt tải. Việc này tạo ra xung nhiễu điện từ ngược dòng làm reset Raspberry Pi 4 lập tức.

Để khắc phục, hệ thống LIVAR-Bot áp dụng sơ đồ **tách nguồn điện độc lập hoàn toàn**:
- **Nguồn cấp cho Raspberry Pi 4, LiDAR và Webcam:** Ssd dụng một sạc dự phòng (Power Bank) đầu ra **5V/3A** ổn định (hoặc khối pin 18650 tích hợp mạch hạ áp DC-DC buck converter chất lượng cao).
- **Nguồn cấp cho Động cơ và Mạch L298N:** Sử dụng 4 viên pin AA (6V) hoặc 2 cell pin 18650 (7.4V) nối trực tiếp vào cọc nguồn `VMS` của mạch cầu H L298N.
- **Đường mát chung (Common Ground):** Nối chân GND của Raspberry Pi 4 với chân GND của mạch L298N để đồng bộ mức điện áp tham chiếu điều khiển tín hiệu PWM nhưng không truyền tải dòng điện động lực.
- **Tụ lọc:** Đấu thêm tụ hóa song song $100\mu F - 1000\mu F$ gần đầu nguồn L298N để dập tắt các xung điện áp gai.

---

## 3. KIẾN TRÚC PHẦN MỀM & HỆ THỐNG ROS2

### 3.1. Hệ điều hành và Nền tảng
- **Hệ điều hành:** Ubuntu Server 24.04 LTS (Hỗ trợ tốt nhất, tiết kiệm tài nguyên do không khởi chạy giao diện Desktop).
- **Robot Middleware:** ROS2 Jazzy Jalisco (Bản phân phối LTS hỗ trợ đến năm 2029, cung cấp cơ chế bảo mật DDS hiện đại).

### 3.2. Cấu hình URDF và TF Tree
Hệ tọa độ TF (Transform Tree) là trái tim định vị của robot. Nó định nghĩa kích thước hình học và vị trí các cảm biến so với tâm quay của robot (`base_link`).

Cấu trúc TF Tree của LIVAR-Bot được thiết lập như sau:
```
map (Bản đồ thế giới cố định)
 └── odom (Hệ tọa độ tích lũy odometry)
      └── base_link (Tâm robot vật lý)
           ├── laser_frame (LiDAR RPLIDAR A1M8) -> Đặt tại tâm r=0, z=0.08m
           ├── camera_link (Webcam USB) -> Đặt lệch tiến x=0.08m, z=0.05m
           └── imu_link (MPU-6050) -> Đặt gần tâm z=0.02m
```

Tệp mô tả robot [livar_bot.urdf.xacro](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/urdf/livar_bot.urdf.xacro) định nghĩa các mối nối tĩnh (fixed joints) để node `robot_state_publisher` phát quảng bá cấu trúc này lên hệ thống với tần số cao.

### 3.3. Hợp nhất Odometry và Bộ lọc EKF
Vì robot sử dụng động cơ DC nhỏ **không có encoder cơ học**, sai số tích lũy odometry thuần túy từ PWM của động cơ sẽ trôi lệch rất nhanh (drift). Giải pháp hợp nhất cảm biến (Sensor Fusion) được thực hiện qua bộ lọc Kalman mở rộng (EKF) từ package `robot_localization`:
- **Động cơ ước tính (`/odom`):** Node `motor_odom_node.py` ước lượng vận tốc tuyến tính $v$ dựa vào mức PWM điều khiển gửi đi và tính toán lý thuyết động học vi phân. Do độ trượt bánh lớn, covariance được cấu hình rất cao ($0.5$).
- **IMU MPU-6050 (`/imu/data`):** Node `imu_node.py` giao tiếp qua bus I2C đọc trực tiếp vận tốc góc yaw ($\omega_z$) từ con quay hồi chuyển với sai số cực nhỏ.
- **Hợp nhất EKF:** Package `robot_localization` chạy node EKF đăng ký nhận cả `/odom` và `/imu/data`, áp dụng thuật toán lọc Kalman mở rộng để sinh ra tọa độ đã tối ưu `/odometry/filtered` gửi cho bộ SLAM và dẫn đường.

### 3.4. Bản đồ hóa (SLAM) & Dẫn đường (Nav2)
- **SLAM Toolbox:** Cấu hình chạy chế độ trực tuyến không đồng bộ (online async) với file tham số [mapper_params_online_async.yaml](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/config/mapper_params_online_async.yaml). Để tiết kiệm tài nguyên CPU của Raspberry Pi 4, độ phân giải lưới bản đồ được điều chỉnh lên **0.10m** (thay vì mặc định 0.05m), tần suất cập nhật bản đồ giảm xuống **0.5 Hz** ($minimum\_time\_interval = 2.0s$).
- **Định vị AMCL:** Khi hoạt động trên bản đồ tĩnh đã quét sẵn, bộ định vị Monte Carlo thích ứng (AMCL) được kích hoạt để ước lượng vị trí robot bằng cách đối chiếu tia quét LiDAR thực tế với các bức tường trong bản đồ cũ.
- **Hệ thống dẫn đường Nav2:** Cấu hình thuật toán điều khiển bám quỹ đạo Pure Pursuit xoay (`RotationShimController` kết hợp `RegulatedPurePursuitController`) tối ưu hóa khả năng bám cung đường gấp và xoay tại chỗ của robot hai bánh vi phân.

### 3.5. Thị giác AI YOLOv11n và Dừng khẩn cấp kép
Hệ thống kết hợp hai tầng bảo vệ tránh vật cản:

```
                  ┌──────────────────────┐
                  │   /cmd_vel_raw       │ (Lệnh lái từ Nav2/Joystick)
                  └──────────┬───────────┘
                             │
                             ▼
 ┌──────────────┐  /scan  ┌──────────────────────┐  /yolo_detections  ┌─────────────┐
 │ LiDAR Sensor │────────▶│ Fusion Decision Node │◀───────────────────│ YOLOv11 Node│
 └──────────────┘         └──────────┬───────────┘                    └─────────────┘
                                     │
                                     ▼ Lọc logic tránh vật cản
                  ┌──────────────────────┐
                  │   /cmd_vel           │ (Gửi trực tiếp đến động cơ)
                  └──────────────────────┘
```

1. **LiDAR Safety Zone (Bộ lọc Cứng - Safety Node / Fusion Node):**
   - Quét góc hình quạt 90 độ phía trước robot ($-\pi/4$ đến $+\pi/4$).
   - Nếu phát hiện bất kỳ điểm phản xạ nào trong phạm vi an toàn **< 30cm**, trạng thái `lidar_emergency_stop` lập tức kích hoạt, ép vận tốc tiến về `0.0` ngay lập tức để bảo vệ robot khỏi va chạm vật lý, chỉ cho phép lùi hoặc xoay tại chỗ.
2. **AI Semantic Avoidance (Bộ lọc Ngữ nghĩa Mềm - YOLOv11 Node):**
   - Webcam USB ghi hình ảnh thô. Node `yolo_node.py` thu nhỏ ảnh về kích thước $320\times 320$ px và sử dụng mô hình YOLOv11n INT8 lượng tử hóa để nhận diện.
   - **Vật cản nguy cơ cuốn chổi (Stop Classes - `['cable', 'sock', 'wire']`):** Nếu AI phát hiện dây điện, tất chân, dây cáp ở gần, robot dừng tiến hoàn toàn (Safety Stop) để tránh chổi hút cuốn vào làm kẹt động cơ.
   - **Vật cản nhẹ/thông thường (Slow Classes - `['cup', 'shoe', 'slipper', 'toy']`):** Nếu phát hiện giày dép, cốc nước, đồ chơi trẻ em, robot tự động giảm **50% tốc độ tiến** (`slowdown_factor = 0.5`) để đi qua cẩn thận hoặc chờ hệ thống lập kế hoạch tránh đường của Nav2 tìm lối đi mới.

---

## 4. CỔNG KẾT NỐI BACKEND (FASTAPI API GATEWAY)

FastAPI đóng vai trò là một "Gateway Trung gian" kết nối toàn bộ hệ sinh thái ROS2 trên robot với trình duyệt web của người dùng thông qua luồng dữ liệu thời gian thực có độ trễ cực thấp.

### 4.1. Kiến trúc Đa luồng (Multi-threading)
Để FastAPI (Uvicorn server) không chặn luồng quay truyền nhận bản tin của ROS2 (`rclpy.spin()`), mã nguồn [web_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/web_node.py) triển khai Uvicorn chạy trên một luồng phụ tách biệt (Daemon Thread). Hai luồng này chia sẻ và trao đổi dữ liệu an toàn thông qua biến toàn cục được đồng bộ bằng khóa `threading.Lock()`.

### 4.2. Các API chính cung cấp:
- **WebSocket Gateway (`WS /api/ws`):** Kênh giao tiếp hai chiều thời gian thực với tần suất **10Hz**:
  - **Hướng gửi đi (Telemetry):** Gửi tọa độ robot ($x, y, \theta$), vận tốc thực tế, trạng thái dừng khẩn cấp của LiDAR và AI, danh sách vật thể YOLO đang phát hiện, nhiệt độ CPU Pi 4 và dung lượng pin dự tính.
  - **Hướng nhận về (Control):** Nhận trực tiếp lệnh điều khiển thủ công (Joystick teleop x, z) hoặc các lệnh chuyển đổi chế độ hoạt động (Tự động / Thủ công).
  - **Bản đồ hóa:** Khi client kết nối, server lập tức gửi gói tin `map` chứa mảng Occupancy Grid và các siêu dữ liệu kích thước bản đồ.
- **MJPEG Video Streaming (`GET /api/stream`):** Subcribe hình ảnh thô từ camera, nén ảnh sang định dạng JPEG bằng OpenCV và stream trực tiếp dạng luồng ảnh liên tiếp (multipart/x-mixed-replace) giúp hiển thị khung hình mượt mà trên thẻ `<img>` của trình duyệt không cần thư viện bên thứ ba phức tạp.

### 4.3. Cơ chế Giả lập (Mock Mode)
Khi chạy trên máy tính lập trình phát triển (Windows/Mac) không cài đặt ROS2 hoặc không nối cảm biến thật, tệp `web_node.py` tự động kích hoạt **Mock ROS2 simulation mode** (`use_mock_ros:=true`).
- Tự động sinh bản đồ mô phỏng có tường bao quanh và các phòng ảo.
- Mô phỏng động học robot vi phân (Unicycle dynamics) tích lũy vị trí khi nhận lệnh joystick.
- Sinh luồng dữ liệu LiDAR quét 360 độ ảo va chạm với tường phòng giả lập.
- Tạo video stream giả lập lưới nền xanh với các bounding box YOLO và nhãn nhận diện xuất hiện ngẫu nhiên theo thời gian để dễ dàng phát triển frontend một cách độc lập.

---

## 5. GIAO DIỆN ĐIỀU KHIỂN (REACT WEB DASHBOARD)

Giao diện Web Dashboard của LIVAR-Bot nằm trong thư mục `web/` được xây dựng bằng React 19 và Vite, tuân thủ các tiêu chuẩn thiết kế cao cấp nhất:
- **Thẩm mỹ Dark-Mode Sleek:** Sử dụng bảng màu tối làm chủ đạo (zinc-900/950), tạo độ sâu giao diện bằng kỹ thuật phủ lớp kính (glassmorphism), các nút điều khiển có viền phản xạ ánh sáng (refracted borders) và các dải đèn LED trạng thái màu xanh ngọc phát sáng (Emerald neon glows).
- **Bố cục Bento Grid:** Sắp xếp gọn gàng các mô-đun trên một màn hình dashboard responsive, hiển thị đầy đủ thông tin mà không gây rối mắt.

### Các Widget chính trong giao diện:
1. **Bản đồ trực quan (MapView):** Sử dụng thẻ HTML5 Canvas tự vẽ mạng lưới Occupancy Grid thu nhận từ robot. Hiển thị vị trí robot bằng icon mũi tên chỉ góc hướng đầu, vẽ vệt di chuyển lịch sử và các tia quét khoảng cách màu đỏ của LiDAR xung quanh thân robot thời gian thực.
2. **Camera Stream (CameraView):** Thẻ hiển thị luồng video MJPEG truyền trực tiếp từ camera. Khi có trạng thái dừng khẩn cấp do LiDAR hoặc YOLO, khung camera sẽ nhấp nháy đỏ báo động kèm thông điệp cảnh báo trực quan.
3. **Bảng đo lường Telemetry (TelemetryPanel):** Hiển thị dạng bảng số liệu động bao gồm tọa độ vị trí ($x, y$), góc quay ($theta$), tốc độ dài/tốc độ góc, nhiệt độ CPU Pi 4, và dung lượng pin.
4. **Bộ điều khiển ảo (VirtualJoystick):** Tích hợp joystick di động (kéo thả bằng chuột hoặc cảm ứng trên màn hình điện thoại). Tự động tính toán góc kéo thành vận tốc tuyến tính/góc và gửi lệnh `/cmd_vel` qua WebSocket ở tần số 10Hz.
5. **Chế độ tự động (Auto Action):** Nút chuyển đổi nhanh chế độ hoạt động giữa Tự hành dọn dẹp và Điều khiển thủ công bằng tay.

---

## 6. DANH MỤC MÃ NGUỒN ĐÃ TRIỂN KHAI

### 6.1. Package ROS2 Python (`src/livar_bot/livar_bot/`)

- [gpio_wrapper.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/gpio_wrapper.py)
  - **Chức năng:** Lớp trừu tượng phần cứng (HAL) điều khiển động cơ. Hỗ trợ import Mock chân GPIO để chạy thử không lỗi trên máy tính lập trình và sử dụng thư viện `gpiozero` điều khiển PWM tần số cao trên Raspberry Pi thật.
- [motor_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/motor_node.py)
  - **Chức năng:** Đăng ký nhận topic `/cmd_vel` và tính toán chia tốc độ sang hai bánh xe vi phân, gửi lệnh điều khiển tới `gpio_wrapper.py`.
- [imu_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/imu_node.py)
  - **Chức năng:** Kết nối MPU-6050 qua I2C bằng thư viện `smbus2`. Tự động chuyển đổi thang đo cảm biến gia tốc ($LSB/g$) và góc quay ($LSB/deg/s$) sang hệ SI chuẩn và publish lên `/imu/data`. Hỗ trợ Mock I2C.
- [motor_odom_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/motor_odom_node.py)
  - **Chức năng:** Đọc lệnh tốc độ `/cmd_vel`, ước lượng động học tích lũy và publish bản tin `/odom` chứa tọa độ thô kèm ma trận hiệp phương sai sai số cao ($0.5$).
- [safety_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/safety_node.py)
  - **Chức năng:** Lọc tia quét góc tiến 90 độ của LiDAR `/scan`. Nếu có vật cản gần hơn `safety_distance` (30cm), nó sẽ ghi đè và dừng lệnh tiến gửi ra `/cmd_vel`.
- [yolo_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/yolo_node.py)
  - **Chức năng:** Đăng ký nhận hình ảnh camera, gọi mô hình YOLOv11n suy luận định kỳ (giới hạn 5Hz để tránh nghẽn luồng Pi 4), xuất kết quả phát hiện dạng JSON lên `/yolo_detections`. Hỗ trợ Mock YOLO.
- [fusion_decision_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/fusion_decision_node.py)
  - **Chức năng:** Bộ não đưa ra quyết định tối cùng. Kết hợp LiDAR quét khoảng cách vật lý và danh sách YOLO phân loại vật cản để xuất lệnh `/cmd_vel` an toàn từ `/cmd_vel_raw`. Tích hợp cơ chế timeout 1.0 giây để tự giải phóng robot nếu luồng AI bị đứng frame.
- [web_node.py](file:///d:/AIoT/LIVAR-Bot/src/livar_bot/livar_bot/web_node.py)
  - **Chức năng:** API Gateway chạy server FastAPI và WebSocket kết nối ROS2 và phục vụ static build React frontend. Tích hợp mô phỏng toàn bộ hệ thống ROS2 (Mock Mode).

### 6.2. Dự án React Frontend (`web/src/`)

- [App.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/App.jsx) & [App.css](file:///d:/AIoT/LIVAR-Bot/web/src/App.css)
  - **Chức năng:** Khung điều hướng chính, khởi tạo và duy trì kết nối WebSocket tới Gateway, phân phối trạng thái telemetry cho các component và thiết kế layout bento grid.
- [components/MapView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/MapView.jsx)
  - **Chức năng:** Render bản đồ lưới từ robot, định dạng hướng của robot bằng mũi tên xoay và hiển thị các điểm va chạm LiDAR màu đỏ xung quanh.
- [components/CameraView.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/CameraView.jsx)
  - **Chức năng:** Hiển thị luồng stream video camera thời gian thực, có hiệu ứng chớp nhấp nháy đỏ báo động nguy hiểm.
- [components/TelemetryPanel.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/TelemetryPanel.jsx)
  - **Chức năng:** Bảng đồng hồ số hiển thị vận tốc, tọa độ, IMU pitch/roll/yaw và danh sách đối tượng YOLO.
- [components/VirtualJoystick.jsx](file:///d:/AIoT/LIVAR-Bot/web/src/components/VirtualJoystick.jsx)
  - **Chức năng:** Joystick di động tròn để người dùng rê kéo hướng điều khiển tốc độ di chuyển của robot.

---

## 7. HƯỚNG DẪN BIÊN DỊCH, CHẠY & KIỂM THỬ

### 7.1. Cài đặt các thư viện phụ thuộc
Trước khi biên dịch, hãy cài đặt các thư viện phụ thuộc bằng lệnh:
```bash
# Trên Raspberry Pi chạy Ubuntu 24.04
sudo apt-get update
sudo apt-get install ros-jazzy-sllidar-ros2 ros-jazzy-slam-toolbox \
                     ros-jazzy-navigation2 ros-jazzy-nav2-bringup \
                     ros-jazzy-robot-localization ros-jazzy-usb-cam \
                     ros-jazzy-cv-bridge -y

pip3 install fastapi uvicorn websockets opencv-python ultralytics smbus2 --break-system-packages
```

### 7.2. Biên dịch hệ thống (ROS2 Workspace)
Di chuyển đến thư mục gốc của workspace `d:\AIoT\LIVAR-Bot` (hoặc thư mục workspace trên Pi):
```bash
colcon build --packages-select livar_bot
```
Nạp biến môi trường sau khi biên dịch:
- **Windows PowerShell:**
  ```powershell
  .\install\setup.ps1
  ```
- **Linux Bash (Raspberry Pi):**
  ```bash
  source install/setup.bash
  ```

### 7.3. Biên dịch React Frontend
Di chuyển vào thư mục `web/`:
```bash
cd web
npm install
npm run build
```
Thao tác này sẽ tạo ra thư mục `web/dist` chứa các file tĩnh được tối ưu hóa để node FastAPI phục vụ trực tiếp.

### 7.4. Hướng dẫn khởi chạy các Launch Files

Hệ thống cung cấp các Launch Files tích hợp sẵn để khởi động nhanh chóng các cấu hình khác nhau:

#### A. Khởi chạy Chế độ Giả lập (Mock Mode) trên PC (Windows/Mac)
Để lập trình phát triển nhanh giao diện dashboard mà không cần robot hay ROS2 thật:
```bash
# Chạy trực tiếp qua lệnh ROS2 và tham số giả lập
ros2 run livar_bot web_node --ros-args -p use_mock_ros:=true -p port:=8000
```
Sau đó, mở trình duyệt truy cập địa chỉ: `http://localhost:8000`.

#### B. Khởi chạy toàn bộ hệ thống Robot thực tế (trên Pi 4)
Khởi động tất cả cảm biến vật lý (LiDAR, Camera, IMU), động cơ, bộ lọc EKF, bộ nhận diện YOLOv11 và cổng FastAPI Gateway:
```bash
ros2 launch livar_bot web_dashboard.launch.py port:=8000 use_mock_ros:=false
```

#### C. Khởi chạy cấu hình SLAM quét bản đồ
Để điều khiển robot đi quanh phòng xây dựng bản đồ lưới 2D ban đầu:
```bash
ros2 launch livar_bot slam.launch.py
```
Sau khi hoàn thành quét bản đồ, lưu bản đồ bằng lệnh:
```bash
ros2 run nav2_map_server map_saver_cli -f ~/map
```

#### D. Khởi chạy hệ thống tự hành điều hướng với bản đồ đã có
```bash
ros2 launch livar_bot nav2.launch.py map:=$HOME/map.yaml
```

### 7.5. Chạy Kiểm thử Tự động (Unit Tests)
Hệ thống tích hợp bộ unit test toàn diện cho tất cả các node Python để kiểm chứng logic hoạt động trên PC trước khi đưa lên Pi:
```bash
colcon test --packages-select livar_bot --event-handlers console_cohesion+
```
Kết quả kiểm thử chi tiết có thể được xem qua thư mục `log/test_results/livar_bot/`. Bộ kiểm thử giả lập đầu vào cảm biến và lệnh điều khiển để đảm bảo mã nguồn hoạt động chính xác 100%.

---

## 8. PHÂN TÍCH HIỆU NĂNG, TỐI ƯU HÓA & RỦI RO DỰ PHÒNG

### 8.1. Các tối ưu hóa tài nguyên cho Raspberry Pi 4
Chạy các tác vụ nặng như SLAM và suy luận mạng neural sâu YOLO trên Raspberry Pi 4 yêu cầu các cấu hình tối ưu hóa nghiêm ngặt:
- **Lượng tử hóa YOLO INT8:** Mô hình YOLOv11n gốc có độ chính xác Float32 tiêu tốn rất nhiều chu kỳ CPU/GPU. Bằng cách chuyển đổi lượng tử hóa sang dạng số nguyên **INT8** và thu nhỏ kích cỡ ảnh đầu vào về **320x320 px**, thời gian suy luận (inference time) giảm xuống còn khoảng ~200ms giúp hệ thống duy trì được tần suất nhận diện 5Hz mà không làm đơ giật hệ điều hành.
- **Throttling luồng Camera:** Giới hạn tần suất xử lý hình ảnh camera ở mức 5 FPS. Camera thô vẫn có thể ghi nhận 30 FPS nhưng YOLO chỉ lấy mẫu xử lý 5 hình/giây. Với tốc độ di chuyển robot ~0.2m/s, khoảng cách giữa 2 khung hình AI là ~4cm, hoàn toàn đủ an toàn để phát hiện vật cản sàn nhà.
- **SLAM Toolbox cấu hình nhẹ:** Giảm kích thước phân giải bản đồ lưới (resolution) từ 0.05m tiêu chuẩn xuống **0.10m**. Việc này giảm lượng ô lưới trong Occupancy Grid đi 4 lần, trực tiếp tiết kiệm 75% bộ nhớ RAM và CPU cho tác vụ tính toán đồ thị Pose Graph của SLAM.
- **Tản nhiệt bắt buộc:** Raspberry Pi 4 sẽ tự động hạ xung nhịp chip SoC để bảo vệ nếu nhiệt độ vượt ngưỡng 80°C. Do đó, việc lắp ráp heatsink nhôm dày kết hợp quạt làm mát mini thổi trực tiếp là yêu cầu bắt buộc để duy trì xung nhịp CPU 1.5 GHz ổn định khi chạy AI.

### 8.2. Các rủi ro thường gặp và Phương án xử lý dự phòng

| Rủi ro kỹ thuật | Nguyên nhân | Phương án xử lý dự phòng triển khai |
| :--- | :--- | :--- |
| **Trượt bánh và sai số odom lớn** | Động cơ DC rẻ tiền không có encoder, bánh xe dễ bị trượt trên bề mặt sàn trơn. | Bộ lọc EKF tăng ma trận hiệp phương sai sai số của `/odom` động cơ lên mức cao ($0.5$). Thuật toán sẽ tin tưởng tuyệt đối vào tốc độ xoay từ con quay hồi chuyển IMU và dữ liệu quét biên cạnh của LiDAR để bù trừ vị trí. |
| **Mất kết nối mạng (WiFi Drop)** | Robot đi vào vùng khuất sóng WiFi làm đứt WebSocket truyền telemetry hoặc lệnh joystick ảo. | Thiết lập cơ chế **Heartbeat & Watchdog** trên động cơ: Nếu trong vòng 0.5 giây động cơ không nhận được bất kỳ bản tin điều khiển `/cmd_vel` mới nào, nó sẽ tự động phanh dừng robot lại để tránh việc robot tự chạy tự do đâm vào tường. |
| **Luồng YOLO bị treo khung hình** | Quá nhiệt CPU khiến tiến trình YOLO bị đứng làm giữ nguyên trạng thái báo vật cản. | Trong `fusion_decision_node.py` tích hợp bộ giám sát timeout: Nếu quá 1.0 giây không nhận được gói tin YOLO mới, node quyết định sẽ tự động bỏ qua tín hiệu dừng của AI, nhường quyền kiểm soát an toàn hoàn toàn cho LiDAR vật lý để robot tiếp tục hoạt động. |
| **Nhiễu LiDAR (Kính/Hành lang trống)** | LiDAR bị xuyên qua kính hoặc phản xạ sai ở hành lang hẹp dài không có góc cạnh. | Cấu hình AMCL bổ sung các điểm mốc nhận diện tĩnh và tăng số lượng hạt lọc phân bố (particles) khi khởi động lại để robot định vị chính xác hơn. |

---

## 📄 KẾT LUẬN

Hệ thống robot tự hành **LIVAR-Bot** đã hoàn thành toàn bộ các giai đoạn nền tảng cốt lõi từ thiết kế phần cứng tách nguồn, mô tả TF/URDF, bộ lọc EKF kết hợp IMU/Motor, tích hợp SLAM/Nav2 cho đến tầng thị giác máy tính YOLOv11n thông minh và cổng kết nối điều khiển thời gian thực FastAPI kết hợp React Web Dashboard cao cấp.

Việc thiết kế tách biệt các node xử lý logic đi kèm với bộ unit test toàn diện có mock ảo giúp hệ thống có độ tin cậy cực cao, dễ nâng cấp và phát triển mở rộng trong các giai đoạn tiếp theo (như xây dựng ứng dụng di động Flutter chuyên dụng hay tích hợp chip tăng tốc AI chuyên dụng Google Coral Edge TPU).
