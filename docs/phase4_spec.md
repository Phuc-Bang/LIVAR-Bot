# Đặc tả kỹ thuật: Giai đoạn 4 - Thị giác AI (LIVAR-Bot)

## 1. Mục tiêu
Tích hợp camera USB và công nghệ trí tuệ nhân tạo (YOLOv11) để nâng cấp khả năng nhận diện ngữ nghĩa và né tránh vật cản cho robot:
1. Kết nối Webcam USB bằng node driver `usb_cam` của ROS2, xuất bản hình ảnh thô lên topic `/camera/image_raw`.
2. Triển khai node xử lý ảnh `yolo_node.py` sử dụng thư viện `ultralytics` chạy mô hình YOLOv11n lượng tử hóa INT8 (đầu vào 320x320) để phát hiện các vật cản đặc thù sát sàn nhà (dây điện, tất chân, giày dép, v.v.) với hiệu suất đạt 3–5 FPS trên Raspberry Pi 4.
3. Triển khai node hợp nhất quyết định `fusion_decision_node.py` để kết hợp dữ liệu LiDAR `/scan` và dữ liệu nhận diện AI `/yolo_detections` nhằm lọc lệnh vận tốc điều khiển từ `/cmd_vel_raw` sang `/cmd_vel` gửi tới động cơ:
   - **Bảo vệ LiDAR (Cứng):** Dừng khẩn cấp nếu bất kỳ điểm LiDAR nào ở góc 90 độ phía trước gần hơn khoảng cách an toàn (mặc định 30cm), nhưng cho phép lùi.
   - **Tránh vật cản AI (Mềm/Ngữ nghĩa):** Nếu AI phát hiện vật cản nguy cơ cao (như dây điện, tất chân), robot sẽ dừng ngay lập tức để tránh cuốn vào chổi. Nếu phát hiện vật cản thông thường (như giày dép, cốc nước), robot sẽ giảm 50% tốc độ để đảm bảo an toàn.

## 2. Công nghệ sử dụng
- **Phần cứng**: Webcam USB thông dụng kết nối với cổng USB của Raspberry Pi 4.
- **Thư viện AI**: 
  - `ultralytics` (YOLOv11)
  - `opencv-python` (xử lý ảnh)
  - `cv_bridge` (chuyển đổi định dạng giữa ROS2 Image và OpenCV)
- **ROS2 Packages**:
  - `usb_cam` (driver camera chuẩn của ROS2).
  - `sensor_msgs` (cho bản tin `sensor_msgs/msg/Image` và `sensor_msgs/msg/LaserScan`).
  - `geometry_msgs` (cho bản tin `geometry_msgs/msg/Twist`).
  - `std_msgs` (cho bản tin `std_msgs/msg/String` chứa JSON kết quả nhận diện).

## 3. Bản tin & Giao tiếp (Topics)
- `/camera/image_raw` (`sensor_msgs/msg/Image`): Luồng hình ảnh thô từ camera USB.
- `/yolo_detections` (`std_msgs/msg/String`): Chuỗi JSON danh sách vật thể nhận diện được. Định dạng:
  ```json
  [
    {"class": "cable", "confidence": 0.85, "bbox": [100, 120, 50, 40]},
    {"class": "shoe", "confidence": 0.72, "bbox": [200, 180, 80, 90]}
  ]
  ```
- `/scan` (`sensor_msgs/msg/LaserScan`): Dữ liệu quét khoảng cách từ LiDAR.
- `/cmd_vel_raw` (`geometry_msgs/msg/Twist`): Vận tốc mong muốn từ Nav2 hoặc điều khiển từ xa.
- `/cmd_vel` (`geometry_msgs/msg/Twist`): Vận tốc thực tế sau khi lọc, gửi tới động cơ.

## 4. Các lệnh thực thi
- **Cài đặt dependencies trên Pi 4**:
  ```bash
  sudo apt-get install ros-jazzy-usb-cam ros-jazzy-cv-bridge -y
  pip3 install ultralytics opencv-python --break-system-packages
  ```
- **Chạy Node YOLO (Mock model trên PC)**:
  ```bash
  ros2 run livar_bot yolo_node --ros-args -p use_mock_yolo:=true
  ```
- **Chạy Node Quyết định Hợp nhất**:
  ```bash
  ros2 run livar_bot fusion_decision_node
  ```
- **Khởi chạy file Launch tích hợp (Camera + YOLO + Fusion + SLAM)**:
  ```bash
  ros2 launch livar_bot vision_avoidance.launch.py
  ```

## 5. Cấu trúc thư mục dự án sau khi thêm Giai đoạn 4
```
livar_bot/
├── config/
│   ├── ekf.yaml
│   ├── mapper_params_online_async.yaml
│   └── nav2_params.yaml
├── launch/
│   ├── robot_state_publisher.launch.py
│   ├── odom_imu.launch.py
│   ├── slam.launch.py
│   ├── nav2.launch.py
│   └── vision_avoidance.launch.py (khởi động camera, yolo, fusion_decision và robot base)
├── livar_bot/
│   ├── __init__.py
│   ├── motor_node.py
│   ├── gpio_wrapper.py
│   ├── imu_node.py
│   ├── motor_odom_node.py
│   ├── safety_node.py (được giữ nguyên hoặc thay thế bằng fusion_decision)
│   ├── yolo_node.py (mới - nhận diện vật thể)
│   └── fusion_decision_node.py (mới - hợp nhất LiDAR + AI ra quyết định)
└── test/
    ├── test_gpio_wrapper.py
    ├── test_motor_node.py
    ├── test_imu_node.py
    ├── test_motor_odom_node.py
    ├── test_safety_node.py
    ├── test_yolo_node.py (mới)
    └── test_fusion_decision_node.py (mới)
```

## 6. Ràng buộc & Tiêu chuẩn
- **Mocking**: YOLO Node phải hỗ trợ tùy chọn `use_mock_yolo` (sử dụng một mô hình giả lập phát hiện vật thể ngẫu nhiên hoặc tĩnh) để chạy unit test ổn định trên PC mà không cần tải mô hình YOLOv11 nặng 15MB hoặc yêu cầu phần cứng GPU/PyTorch thật.
- **Cấu hình tham số**:
  - `stop_classes`: Danh sách các lớp gây dừng khẩn cấp (mặc định: `['cable', 'sock', 'wire']`).
  - `slow_classes`: Danh sách các lớp gây giảm tốc độ (mặc định: `['cup', 'shoe', 'slipper', 'toy']`).
  - `slowdown_factor`: Hệ số nhân tốc độ khi gặp vật cản cần giảm tốc (mặc định: `0.5`).

## 7. Tiêu chí thành công
- [ ] Node YOLO chuyển đổi thành công ảnh từ `/camera/image_raw`, nhận diện vật thể và publish dữ liệu dạng JSON lên `/yolo_detections`.
- [ ] Node Quyết định Hợp nhất nhận diện được vật cản nguy hiểm từ LiDAR hoặc AI để dừng hoặc giảm tốc chính xác.
- [ ] Launch file `vision_avoidance.launch.py` chạy lên không có lỗi cú pháp.
- [ ] Bộ unit test mới cho `yolo_node` và `fusion_decision_node` pass 100% trên PC.
