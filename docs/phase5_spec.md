# Đặc tả kỹ thuật: Giai đoạn 5 - Web Dashboard (LIVAR-Bot)

## 1. Mục tiêu
Thiết lập hệ thống giao diện điều khiển và giám sát Web (Web Dashboard) từ xa cho robot:
1. Triển khai một backend **FastAPI** chạy trực tiếp như một node ROS2 Python (`web_node.py`). Backend này chịu trách nhiệm:
   - Đóng vai trò là gateway thu thập thông tin từ ROS2 (bản đồ `/map`, vị trí `/odometry/filtered`, camera `/camera/image_raw`, phát hiện AI `/yolo_detections`).
   - Cung cấp luồng stream video MJPEG tại `/api/stream` cho ảnh camera để hiển thị trực tiếp trên trình duyệt.
   - Cung cấp API WebSocket `/api/ws` và REST API để truyền telemetry thời gian thực (vị trí robot, trạng thái cảm biến, danh sách YOLO) và nhận lệnh điều khiển (teleop joystick, start/stop dọn dẹp).
   - Tự động phục vụ (serve) các file tĩnh của giao diện React frontend được biên dịch sẵn.
2. Xây dựng **React 19 Frontend** (được biên dịch bằng Vite thành các file static đặt trong thư mục `web/dist` để FastAPI phục vụ). Giao diện sử dụng thiết kế cao cấp:
   - **Thẩm mỹ Dark-Mode Sleek:** Sử dụng tông màu xám tối làm chủ đạo (zinc-900/950), kết hợp hiệu ứng kính (glassmorphism), viền phản xạ ánh sáng (refracted borders), và các chi tiết phát sáng xanh neon (Emerald) để hiển thị trạng thái hoạt động.
   - **Bản đồ 2D thời gian thực:** Vẽ bản đồ Occupancy Grid bằng HTML5 Canvas, hiển thị vị trí và góc quay của robot trên bản đồ.
   - **Joystick điều khiển ảo:** Tích hợp bộ điều khiển joystick kéo thả trực quan để điều khiển robot thủ công.
   - **Luồng stream camera:** Hiển thị trực tiếp camera của robot tích hợp khung hình YOLO.
   - **Bảng Telemetry:** Hiển thị thời gian thực vận tốc, cảm biến IMU, trạng thái an toàn của LiDAR và danh sách vật cản YOLO.

## 2. Công nghệ sử dụng
- **Backend**:
  - Python 3.12/3.14, ROS2 Jazzy.
  - `fastapi`, `uvicorn`, `websockets` để tạo server.
  - `opencv-python` (để nén ảnh JPEG và tạo MJPEG stream).
- **Frontend**:
  - React 19, Vite.
  - HTML5 Canvas để render bản đồ.
  - Vanilla CSS (Glassmorphism & Flex/Grid layout).
- **ROS2 Packages**:
  - `livar_bot` (gói hiện tại của chúng ta).
  - `nav_msgs` (cho bản tin `/map` và `/odom`).
  - `sensor_msgs` (cho `/camera/image_raw` và `/scan`).
  - `geometry_msgs` (cho `/cmd_vel`).
  - `std_msgs` (cho `/yolo_detections`).

## 3. Thiết kế API Backend (`web_node.py`)
- **HTTP REST Endpoints**:
  - `GET /`: Phục vụ file `index.html` của React.
  - `GET /assets/{file}`: Phục vụ các file JS/CSS tĩnh.
  - `GET /api/stream`: MJPEG video stream (chuyển đổi từ topic `/camera/image_raw`).
  - `POST /api/control`: Gửi lệnh điều khiển khẩn cấp hoặc chế độ tự động.
- **WebSocket Endpoint**:
  - `WS /api/ws`: Gửi luồng dữ liệu telemetry tần suất 10Hz:
    ```json
    {
      "robot_pose": {"x": 1.2, "y": 0.5, "theta": 1.57},
      "lidar_emergency": false,
      "yolo_emergency": false,
      "yolo_detections": [{"class": "shoe", "confidence": 0.82}],
      "velocity": {"linear": 0.1, "angular": 0.0}
    }
    ```

## 4. Các lệnh thực thi
- **Cài đặt các gói phụ thuộc trên Pi 4**:
  ```bash
  pip3 install fastapi uvicorn websockets opencv-python --break-system-packages
  ```
- **Chạy Web Node (Mock ROS2 trên PC)**:
  ```bash
  ros2 run livar_bot web_node --ros-args -p use_mock_ros:=true
  ```
- **Khởi chạy file launch tích hợp toàn bộ (gồm cả Web Node)**:
  ```bash
  ros2 launch livar_bot web_dashboard.launch.py
  ```

## 5. Cấu trúc thư mục dự án sau khi thêm Giai đoạn 5
```
livar_bot/
├── config/
│   └── ...
├── launch/
│   ├── ...
│   └── web_dashboard.launch.py (khởi động odom, lidar, yolo, fusion và web_node)
├── livar_bot/
│   ├── ...
│   └── web_node.py (mới - ROS2 Node tích hợp FastAPI server)
├── web/ (mới - Thư mục dự án React Frontend)
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx
│   │   ├── App.css (quy chuẩn taste-skill cao cấp)
│   │   └── components/
│   │       ├── CameraView.jsx
│   │       ├── VirtualJoystick.jsx
│   │       ├── MapView.jsx
│   │       └── TelemetryPanel.jsx
│   └── dist/ (chứa bản build static để web_node.py phục vụ)
└── test/
    ├── ...
    └── test_web_node.py (mới)
```

## 6. Ràng buộc & Tiêu chuẩn
- **Build Độc lập**: React App trong thư mục `web/` phải được biên dịch sẵn bằng `npm run build` tạo ra thư mục `web/dist/` trước khi đóng gói hoặc chạy node `web_node.py`. File tĩnh của frontend sẽ được cài đặt và lưu trữ trong thư mục share của ROS2 package để node tìm thấy khi triển khai.
- **Hoạt động không đồng bộ (Async/Threading)**: Node `web_node.py` phải chạy Uvicorn server trong một luồng riêng (thread) để không chặn luồng chính của `rclpy.spin()`.
- **Thẩm mỹ UI**: Menu và thanh trạng thái hiển thị rõ ràng chỉ số WiFi, nhiệt độ CPU Pi 4 (mock), dung lượng pin (mock) để người điều khiển có cảm giác vận hành robot thật.

## 7. Tiêu chí thành công
- [ ] Node `web_node.py` khởi động thành công, lắng nghe tại cổng `8000`.
- [ ] Giao cập WebSocket `/api/ws` truyền nhận chính xác dữ liệu vị trí và cảm biến.
- [ ] Video stream `/api/stream` hoạt động mượt mà hiển thị đúng ảnh camera.
- [ ] Web giao diện điều khiển React được build thành công, hiển thị đầy đủ các widget và phản hồi ngay lập tức khi di chuyển joystick.
- [ ] Bộ unit test cho `web_node.py` chạy thành công.
