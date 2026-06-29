# 📡 Hướng Dẫn Cài Đặt & Cấu Hình Raspberry Pi Cho Cảm Biến LiDAR RPLIDAR A1

Tài liệu này hướng dẫn chi tiết từng bước từ cài đặt hệ điều hành cho Raspberry Pi 4, cài đặt ROS2 Jazzy, cấu hình cổng kết nối serial cố định bằng udev rule, cho đến chạy thử nghiệm kiểm tra dữ liệu LiDAR.

---

## 📌 MỤC LỤC
1. [Cài đặt Hệ Điều Hành cho Raspberry Pi 4](#1-cài-đặt-hệ-điều-hành-cho-raspberry-pi-4)
2. [Cấu hình SSH & Kết nối từ xa](#2-cấu-hình-ssh--kết-nối-từ-xa)
3. [Cài đặt ROS2 Jazzy Jalisco](#3-cài-đặt-ros2-jazzy-jalisco)
4. [Đấu nối & Cấu hình cổng Serial cho LiDAR](#4-đấu-nối--cấu-hình-cổng-serial-cho-lidar)
5. [Cài đặt Driver & Khởi chạy Kiểm thử LiDAR](#5-cài-đặt-driver--khởi-chạy-kiểm-thử-lidar)
6. [Các lỗi thường gặp và Cách xử lý (Troubleshooting)](#6-các-lỗi-thường-gặp-và-cách-xử-lý-troubleshooting)

---

## 1. Cài đặt Hệ Điều Hành cho Raspberry Pi 4

Dự án **LIVAR-Bot** sử dụng **ROS2 Jazzy** làm middleware chính. Bản phân phối ROS2 này hoạt động tối ưu nhất trên **Ubuntu Server 24.04 LTS (Noble Numbat)**.

### Các bước thực hiện nạp hệ điều hành:
1. Tải và cài đặt phần mềm **Raspberry Pi Imager** trên máy tính cá nhân của bạn.
2. Cắm thẻ nhớ MicroSD (khuyên dùng từ 32GB trở lên, chuẩn Class 10/U3 để đạt tốc độ tốt nhất) vào đầu đọc thẻ trên máy tính.
3. Mở phần mềm Raspberry Pi Imager:
   - **Device:** Chọn `Raspberry Pi 4`.
   - **Operating System:** Chọn `Other general-purpose OS` -> `Ubuntu` -> **`Ubuntu Server 24.04 LTS (64-bit)`**.
   - **Storage:** Chọn thẻ nhớ MicroSD của bạn.
4. Nhấn **Next**. Khi bảng tùy chỉnh cài đặt hiện ra, hãy chọn **Edit Settings** (OS Customization) để cấu hình trước:
   - **General:**
     - Thiết lập tên máy tính (Hostname): `livar-bot`
     - Đặt tài khoản (Username): `ubuntu` và mật khẩu tùy ý (ví dụ: `livar2026`).
     - Điền cấu hình WiFi nhà bạn (SSID và Mật khẩu WiFi) để Pi tự động kết nối sau khi khởi động.
   - **Services:**
     - Tích chọn **Enable SSH** (để quản lý Pi từ xa không cần màn hình).
5. Nhấn **Save** và tiến hành ghi (Write) hệ điều hành vào thẻ nhớ. Quá trình này sẽ mất từ 5-10 phút.

---

## 2. Cấu hình SSH & Kết nối từ xa

Sau khi quá trình ghi thẻ hoàn tất, hãy lắp thẻ nhớ vào Raspberry Pi 4 và cấp nguồn cho Pi. Đợi khoảng 1 - 2 phút để Pi hoàn thành lượt khởi động đầu tiên và tự động kết nối vào mạng WiFi.

### Các bước kết nối:
1. **Tìm địa chỉ IP của Pi:**
   - Bạn có thể dùng điện thoại hoặc máy tính chạy ứng dụng quét IP trong mạng nội bộ (như *Advanced IP Scanner* hoặc *Fing*). Tìm thiết bị có tên là `livar-bot` hoặc nhà sản xuất là `Raspberry Pi Foundation`.
2. **Kết nối SSH:**
   - Mở Terminal (trên Linux/macOS) hoặc PowerShell/CMD (trên Windows) và gõ lệnh sau:
     ```bash
     ssh ubuntu@<IP_CUA_PI>
     ```
     *(Thay thế `<IP_CUA_PI>` bằng địa chỉ IP bạn vừa tìm được. Ví dụ: `ssh ubuntu@192.168.1.15`)*
   - Nhập mật khẩu bạn đã thiết lập ở bước cài đặt trước đó để đăng nhập.
3. **Cập nhật hệ thống:**
   - Sau khi đăng nhập thành công, hãy cập nhật tất cả gói hệ điều hành lên phiên bản mới nhất:
     ```bash
     sudo apt update && sudo apt upgrade -y
     ```

---

## 3. Cài đặt ROS2 Jazzy Jalisco

Chạy lần lượt các lệnh sau trên terminal SSH của Raspberry Pi 4 để cài đặt phiên bản ROS2 mới nhất:

### Bước 3.1: Thiết lập ngôn ngữ hệ thống (Locale)
Đảm bảo hệ điều hành hỗ trợ đầy đủ bảng mã UTF-8:
```bash
sudo apt update && sudo apt install locales -y
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8
```

### Bước 3.2: Kích hoạt Repository của Ubuntu
```bash
sudo apt install software-properties-common -y
sudo add-apt-repository universe -y
```

### Bước 3.3: Thêm khóa bảo mật ROS2 GPG Key và Source List
```bash
sudo apt update && sudo apt install curl -y
sudo curl -sSL https://raw.githubusercontent.com/ros2/rosdistro/master/ros.key -o /usr/share/keyrings/ros-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/ros-archive-keyring.gpg] http://packages.ros.org/ros2/ubuntu $(. /etc/os-release && echo $UBUNTU_CODENAME) main" | sudo tee /etc/apt/sources.list.d/ros2.list > /dev/null
```

### Bước 3.4: Cài đặt gói ROS2 Base và Công cụ phát triển
```bash
sudo apt update
sudo apt install ros-jazzy-ros-base ros-dev-tools -y
```

### Bước 3.5: Cấu hình biến môi trường tự động
Để không phải gõ lại lệnh nạp môi trường ROS2 mỗi lần mở terminal mới, hãy thêm dòng lệnh nạp vào tệp cấu hình khởi động:
```bash
echo "source /opt/ros/jazzy/setup.bash" >> ~/.bashrc
source ~/.bashrc
```

---

## 4. Đấu nối & Cấu hình cổng Serial cho LiDAR

Cảm biến **RPLIDAR A1M8** đi kèm một mạch chuyển đổi nhỏ USB-to-UART. 

### Bước 4.1: Kết nối vật lý
- Cắm một đầu cáp dẹt từ LiDAR vào mạch chuyển đổi UART.
- Dùng cáp Micro-USB kết nối từ mạch chuyển đổi UART vào một trong các cổng USB của Raspberry Pi 4 (khuyên dùng cổng USB 2.0 màu đen vì LiDAR không yêu cầu băng thông cao như camera).

### Bước 4.2: Cấp quyền truy cập cổng Serial vĩnh viễn
Mặc định trên Linux, các cổng truyền thông nối tiếp chỉ cho phép tài khoản quản trị đọc ghi. Để tài khoản `ubuntu` thường chạy được code ROS2 truy xuất LiDAR trực tiếp:
```bash
sudo usermod -a -G dialout $USER
```
> [!IMPORTANT]
> Sau khi chạy lệnh trên, bạn phải **đăng xuất (gõ `exit`) và đăng nhập lại SSH** để hệ điều hành cập nhật nhóm quyền mới cho tài khoản.

### Bước 4.3: Thiết lập udev rules để cố định cổng LiDAR (`/dev/rplidar`)
Khi robot cắm thêm camera USB hoặc mạch nạp vi điều khiển, hệ điều hành Linux sẽ gán tên cổng ngẫu nhiên là `/dev/ttyUSB0` hoặc `/dev/ttyUSB1`. Nếu không cố định, code của bạn sẽ bị lỗi không tìm thấy cảm biến sau mỗi lần khởi động lại Pi.

Mạch chuyển đổi RPLIDAR A1 sử dụng chip **Silicon Labs CP2102**. Chúng ta sẽ tạo một quy tắc udev để định danh chính xác thiết bị này:

1. Tạo tệp quy tắc udev mới:
   ```bash
   sudo nano /etc/udev/rules.d/rplidar.rules
   ```
2. Nhập chính xác dòng cấu hình dưới đây vào tệp:
   ```udev
   KERNEL=="ttyUSB*", ATTRS{idVendor}=="10c4", ATTRS{idProduct}=="ea60", MODE:="0666", SYMLINK+="rplidar"
   ```
   *(Dòng lệnh này lọc tất cả cổng serial có mã Vendor ID `10c4` và Product ID `ea60` của chip CP210x, phân quyền `0666` đọc ghi công khai và tạo liên kết mềm có tên là `rplidar`)*
3. Nhấn tổ hợp phím **Ctrl + O**, nhấn **Enter** để lưu tệp, sau đó nhấn **Ctrl + X** để thoát khỏi trình soạn thảo nano.
4. Áp dụng ngay quy tắc udev vừa tạo mà không cần khởi động lại Pi:
   ```bash
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```
5. Rút dây USB của LiDAR ra và cắm lại. Sau đó kiểm tra xem cổng ảo `/dev/rplidar` đã xuất hiện chưa:
   ```bash
   ls -l /dev/rplidar
   ```
   *Kết quả mong đợi sẽ hiển thị dạng:*
   `lrwxrwxrwx 1 root root 7 Jun 22 14:30 /dev/rplidar -> ttyUSB0` (tự động liên kết thẳng đến cổng ttyUSB thực tế).

---

## 5. Cài đặt Driver & Khởi chạy Kiểm thử LiDAR

### Bước 5.1: Cài đặt driver sllidar_ros2
Nhờ hệ sinh thái ROS2 phong phú, driver cho RPLIDAR đã được đóng gói sẵn để cài đặt qua apt:
```bash
sudo apt update
sudo apt install ros-jazzy-sllidar-ros2 -y
```

### Bước 5.2: Chạy thử nghiệm Driver LiDAR qua CLI
Chạy lệnh dưới đây để khởi động driver LiDAR với đường dẫn cổng cố định `/dev/rplidar` và tốc độ truyền baudrate mặc định của dòng A1 là `115200`:
```bash
ros2 run sllidar_ros2 sllidar_node --ros-args -p serial_port:=/dev/rplidar -p serial_baudrate:=115200 -p frame_id:=laser_frame
```
*Dấu hiệu chạy thành công:*
- Motor của cảm biến LiDAR bắt đầu quay đều 360 độ.
- Đèn LED đỏ trên mạch cảm biến nhấp nháy liên tục.
- Màn hình terminal hiển thị log kết nối thành công: `[sllidar_node]: SLLidar running...`

### Bước 5.3: Kiểm tra luồng dữ liệu LiDAR
Để nguyên terminal chạy driver ở trên, mở thêm một cửa sổ Terminal SSH thứ hai vào Raspberry Pi để kiểm thử:

1. **Kiểm tra tần số nhận gói tin của topic `/scan`:**
   ```bash
   ros2 topic hz /scan
   ```
   *Kết quả mong đợi:* Tần số ổn định trong khoảng **5.5 Hz đến 8.0 Hz** (tốc độ quay tiêu chuẩn của RPLIDAR A1).
2. **Kiểm tra thông số cấu trúc dữ liệu thô:**
   ```bash
   ros2 topic echo /scan --num-inflated-messages 1
   ```
   *Kết quả mong đợi:* Bạn sẽ thấy cấu trúc bản tin `sensor_msgs/msg/LaserScan` bao gồm:
   - `angle_min`: Góc quét nhỏ nhất (thường là $-\pi$ rad = $-180^\circ$).
   - `angle_max`: Góc quét lớn nhất ($\pi$ rad = $180^\circ$).
   - `ranges`: Mảng chứa khoảng cách quét được (đơn vị: mét) của các tia xung quanh.

---

## 6. Các lỗi thường gặp và Cách xử lý (Troubleshooting)

### 🔴 Lỗi 1: Cảm biến không quay hoặc quay giật cục rồi dừng
*   **Nguyên nhân:** Cổng USB của Raspberry Pi bị quá tải dòng điện (không đủ cấp nguồn 5V/500mA khởi động cho motor LiDAR), hoặc cáp USB kết nối quá dài gây sụt áp.
*   **Cách xử lý:** 
    - Đảm bảo nguồn cấp cho Raspberry Pi là nguồn ổn định 5V/3A chuẩn.
    - Cắm LiDAR trực tiếp vào cổng USB của Pi, không cắm qua các hub USB không có nguồn phụ.
    - Rút bớt các thiết bị USB khác không cần thiết (như phím, chuột vật lý) ra khỏi Pi.

### 🔴 Lỗi 2: Lỗi khởi chạy `Error, cannot bind to the specified serial port /dev/rplidar`
*   **Nguyên nhân:** Cổng serial đang bị chiếm dụng bởi một tiến trình khác, hoặc cấu hình sai Baudrate, hoặc udev rule chưa tạo thành công liên kết `/dev/rplidar`.
*   **Cách xử lý:**
    - Kiểm tra xem cổng tồn tại hay không bằng lệnh: `ls -l /dev/rplidar`
    - Đảm bảo bạn đang gõ tham số tốc độ baudrate là `115200`. (Lưu ý: RPLIDAR dòng A2/A3 chạy ở baudrate `256000`, chỉ có dòng A1 chạy ở `115200`).
    - Tìm xem có tiến trình nào đang chiếm cổng serial không: `sudo fuser -v /dev/rplidar` và tắt tiến trình đó đi nếu có.

---
*Chúc bạn cấu hình hệ thống thành công! Hãy phản hồi lại nếu bạn gặp bất kỳ lỗi nào trong các bước trên.*
