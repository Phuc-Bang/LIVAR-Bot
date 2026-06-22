import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from geometry_msgs.msg import Twist
from std_msgs.msg import String
import math
import json

class FusionDecisionNode(Node):
    def __init__(self):
        super().__init__('fusion_decision_node')

        # Khai báo các tham số điều chỉnh hành vi tránh vật cản
        self.declare_parameter('safety_distance', 0.30)  # mét (khoảng cách an toàn của LiDAR)
        self.declare_parameter('slowdown_factor', 0.5)    # hệ số giảm tốc khi gặp vật cản mềm/ngữ nghĩa
        self.declare_parameter('stop_classes', ['cable', 'sock', 'wire'])
        self.declare_parameter('slow_classes', ['cup', 'shoe', 'slipper', 'toy'])

        self.safety_distance = self.get_parameter('safety_distance').value
        self.slowdown_factor = self.get_parameter('slowdown_factor').value
        self.stop_classes = self.get_parameter('stop_classes').value
        self.slow_classes = self.get_parameter('slow_classes').value

        # Trạng thái cảm biến
        self.lidar_emergency_stop = False
        self.yolo_emergency_stop = False
        self.yolo_slowdown = False
        
        # Tên vật thể AI đang nhận dạng để hiển thị log
        self.detected_danger_class = ""
        self.detected_slow_class = ""

        # Lưu thời điểm nhận dữ liệu YOLO cuối cùng để quản lý timeout
        self.last_yolo_time = self.get_clock().now()

        # Subscribers
        self.scan_sub = self.create_subscription(
            LaserScan,
            '/scan',
            self.scan_callback,
            10
        )
        self.yolo_sub = self.create_subscription(
            String,
            '/yolo_detections',
            self.yolo_callback,
            10
        )
        self.cmd_raw_sub = self.create_subscription(
            Twist,
            '/cmd_vel_raw',
            self.cmd_raw_callback,
            10
        )

        # Publisher
        self.cmd_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.get_logger().info("FusionDecisionNode has been started.")

    def scan_callback(self, msg: LaserScan) -> None:
        self.lidar_emergency_stop = False
        
        # Góc quét kiểm tra phía trước: -45 deg (-pi/4) tới +45 deg (pi/4)
        angle_min_filter = -math.pi / 4.0
        angle_max_filter = math.pi / 4.0

        for i, dist in enumerate(msg.ranges):
            angle = msg.angle_min + i * msg.angle_increment
            # Chuẩn hóa góc quay về [-pi, pi]
            angle = math.atan2(math.sin(angle), math.cos(angle))

            if angle_min_filter <= angle <= angle_max_filter:
                # Nếu khoảng cách LiDAR nằm trong vùng nguy hiểm
                if msg.range_min < dist < self.safety_distance:
                    self.lidar_emergency_stop = True
                    break

    def yolo_callback(self, msg: String) -> None:
        self.last_yolo_time = self.get_clock().now()
        self.yolo_emergency_stop = False
        self.yolo_slowdown = False
        self.detected_danger_class = ""
        self.detected_slow_class = ""

        try:
            detections = json.loads(msg.data)
            for det in detections:
                cls = det.get('class')
                conf = det.get('confidence', 0.0)

                # Chỉ xử lý các phát hiện có độ tin cậy tốt (conf >= 0.5)
                if conf >= 0.5:
                    if cls in self.stop_classes:
                        self.yolo_emergency_stop = True
                        self.detected_danger_class = cls
                    elif cls in self.slow_classes:
                        self.yolo_slowdown = True
                        self.detected_slow_class = cls
        except Exception as e:
            self.get_logger().error(f"Error parsing YOLO JSON detections: {str(e)}")

    def cmd_raw_callback(self, msg: Twist) -> None:
        now = self.get_clock().now()
        yolo_dt = (now - self.last_yolo_time).nanoseconds / 1e9

        # Quản lý Timeout: Nếu quá 1.0 giây không nhận được dữ liệu YOLO mới,
        # tự động hủy trạng thái chặn hoặc giảm tốc do AI để tránh khóa chết robot.
        if yolo_dt > 1.0:
            self.yolo_emergency_stop = False
            self.yolo_slowdown = False

        output_msg = Twist()

        # 1. Kiểm tra trạng thái DỪNG khẩn cấp (LiDAR hoặc AI phát hiện vật cản nguy hiểm)
        if (self.lidar_emergency_stop or self.yolo_emergency_stop) and msg.linear.x > 0.0:
            output_msg.linear.x = 0.0
            output_msg.angular.z = 0.0
            
            if self.lidar_emergency_stop:
                self.get_logger().warn(
                    "Obstacle ahead! cmd_vel forward command blocked.", 
                    throttle_duration_sec=1.0
                )
            else:
                self.get_logger().warn(
                    f"AI detected dangerous obstacle ({self.detected_danger_class})! cmd_vel forward command blocked.", 
                    throttle_duration_sec=1.0
                )
        # 2. Kiểm tra trạng thái GIẢM tốc độ (AI phát hiện vật cản mềm/giày dép...)
        elif self.yolo_slowdown and msg.linear.x > 0.0:
            output_msg.linear.x = msg.linear.x * self.slowdown_factor
            output_msg.angular.z = msg.angular.z
            self.get_logger().info(
                f"AI detected obstacle ({self.detected_slow_class}) ahead. Slowing down.", 
                throttle_duration_sec=1.0
            )
        # 3. Trạng thái an toàn bình thường (hoặc đang lùi xe)
        else:
            output_msg.linear.x = msg.linear.x
            output_msg.angular.z = msg.angular.z

        # Publish lệnh tốc độ sau cùng
        self.cmd_pub.publish(output_msg)

def main(args=None):
    rclpy.init(args=args)
    node = FusionDecisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
