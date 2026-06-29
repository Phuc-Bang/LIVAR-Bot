#!/usr/bin/env python3
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
import math
import os
import time

class LidarTestNode(Node):
    def __init__(self):
        super().__init__('lidar_test_node')
        
        # Đăng ký nhận dữ liệu từ topic /scan
        self.subscription = self.create_subscription(
            LaserScan,
            '/scan',
            self.scan_callback,
            10
        )
        
        self.last_callback_time = None
        self.frequencies = []
        self.safety_distance = 0.30  # Khoảng cách an toàn trước mặt (mét)
        
        # Báo cáo khởi động thành công
        self.print_header()

    def print_header(self):
        os.system('clear' if os.name == 'posix' else 'cls')
        print("===============================================================")
        print("    📡 BỘ CHẨN ĐOÁN VÀ KIỂM THỬ NHANH LiDAR (ROS2 NODE)       ")
        print("===============================================================")
        print(" Trạng thái: Đang đợi nhận gói tin đầu tiên từ topic '/scan'...")
        print(" Mẹo: Đảm bảo node driver 'sllidar_node' đã được chạy trước!")
        print(" Nhấn Ctrl+C để thoát.")
        print("===============================================================")

    def scan_callback(self, msg: LaserScan):
        current_time = time.time()
        
        # 1. Tính toán tần số nhận tin (Hz)
        hz = 0.0
        if self.last_callback_time is not None:
            dt = current_time - self.last_callback_time
            if dt > 0:
                hz = 1.0 / dt
                self.frequencies.append(hz)
                # Chỉ lấy trung bình của 20 gói tin gần nhất
                if len(self.frequencies) > 20:
                    self.frequencies.pop(0)
        self.last_callback_time = current_time
        
        avg_hz = sum(self.frequencies) / len(self.frequencies) if self.frequencies else hz

        # 2. Phân tích dữ liệu tia quét
        num_ranges = len(msg.ranges)
        min_dist = float('inf')
        min_angle = 0.0
        
        # Các thông số thống kê cho góc quét phía trước (-45 độ đến +45 độ)
        front_ranges = []
        angle_min_filter = -math.pi / 4.0
        angle_max_filter = math.pi / 4.0

        for i, dist in enumerate(msg.ranges):
            # Bỏ qua các tia có giá trị lỗi (ngoài khoảng đo của cảm biến)
            if dist < msg.range_min or dist > msg.range_max or math.isnan(dist) or math.isinf(dist):
                continue
                
            # Tính góc của tia hiện tại
            angle = msg.angle_min + i * msg.angle_increment
            # Chuẩn hóa góc về khoảng [-pi, pi]
            angle = math.atan2(math.sin(angle), math.cos(angle))
            
            # Tìm vật cản gần nhất toàn phần
            if dist < min_dist:
                min_dist = dist
                min_angle = angle
                
            # Lọc riêng vùng phía trước để kiểm tra va chạm
            if angle_min_filter <= angle <= angle_max_filter:
                front_ranges.append(dist)

        # 3. Tính khoảng cách trung bình phía trước và kiểm tra vùng an toàn
        avg_front_dist = sum(front_ranges) / len(front_ranges) if front_ranges else float('inf')
        
        # Trạng thái an toàn: Nếu phát hiện bất kỳ tia nào phía trước gần hơn safety_distance
        is_obstacle_ahead = False
        obstacle_dist = float('inf')
        for dist in front_ranges:
            if dist < self.safety_distance:
                is_obstacle_ahead = True
                if dist < obstacle_dist:
                    obstacle_dist = dist

        # 4. In giao diện báo cáo thời gian thực lên Terminal
        os.system('clear' if os.name == 'posix' else 'cls')
        print("===============================================================")
        print("    📡 BỘ CHẨN ĐOÁN VÀ KIỂM THỬ NHANH LiDAR (ROS2 NODE)       ")
        print("===============================================================")
        print(f" Cổng kết nối cảm biến:  /dev/rplidar (hoặc cổng cấu hình)")
        print(f" Tần số quét (Real-time): {hz:.2f} Hz")
        print(f" Tần số quét (Trung bình):{avg_hz:.2f} Hz")
        print(f" Tổng số tia quét/vòng:   {num_ranges} tia")
        print(f" Khoảng cách đo tối thiểu: {msg.range_min:.2f} m | Tối đa: {msg.range_max:.2f} m")
        print("---------------------------------------------------------------")
        print(" 🔍 PHÂN TÍCH VẬT CẢN TOÀN KHÔNG GIAN (360 ĐỘ):")
        if min_dist != float('inf'):
            min_angle_deg = math.degrees(min_angle)
            print(f"  + Vật cản gần nhất:  \033[93m{min_dist:.3f} m\033[0m")
            print(f"  + Hướng (Góc quay):  \033[93m{min_angle_deg:.1f}°\033[0m")
        else:
            print("  + Không phát hiện vật cản hợp lệ trong tầm đo.")
            
        print("---------------------------------------------------------------")
        print(" 🛡️  PHÂN TÍCH AN TOÀN PHÍA TRƯỚC (GÓC MỞ 90° TRƯỚC MẶT):")
        if front_ranges:
            print(f"  + Số tia bắt vật cản trước mặt: {len(front_ranges)} tia")
            print(f"  + Khoảng cách trung bình:       {avg_front_dist:.3f} m")
            
            # Đánh giá mức độ an toàn
            if is_obstacle_ahead:
                print(f"  + Trạng thái: \033[91m🚨 NGUY HIỂM! VẬT CẢN QUÁ GẦN ({obstacle_dist:.3f} m)\033[0m")
                print(f"  + Logic:      \033[91mKÍCH HOẠT DỪNG KHẨN CẤP (LOCK TIẾN)\033[0m")
            else:
                print(f"  + Trạng thái: \033[92m✅ AN TOÀN (Vùng đệm > {self.safety_distance:.2f}m)\033[0m")
                print(f"  + Logic:      \033[92mCHO PHÉP DI CHUYỂN TỰ DO\033[0m")
        else:
            print("  + Phía trước mặt trống hoàn toàn.")
        print("===============================================================")
        print(" Mẹo: Che tay trước LiDAR để kiểm tra cảnh báo '🚨 NGUY HIỂM!'")
        print(" Nhấn Ctrl+C để dừng.")

def main(args=None):
    rclpy.init(args=args)
    node = LidarTestNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        print("\n\033[94m[Info]\033[0m Đã dừng bộ chẩn đoán LiDAR.")
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()

if __name__ == '__main__':
    main()
