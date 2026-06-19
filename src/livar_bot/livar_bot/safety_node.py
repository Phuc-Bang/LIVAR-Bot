import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from geometry_msgs.msg import Twist
import math

class SafetyNode(Node):
    def __init__(self):
        super().__init__('safety_node')
        
        self.declare_parameter('safety_distance', 0.30)  # mét

        self.safety_distance = self.get_parameter('safety_distance').value
        self.safety_stop = False

        # Subscriber
        self.scan_sub = self.create_subscription(
            LaserScan,
            '/scan',
            self.scan_callback,
            10
        )
        self.cmd_sub = self.create_subscription(
            Twist,
            '/cmd_vel_raw',
            self.cmd_callback,
            10
        )

        # Publisher
        self.publisher = self.create_publisher(Twist, '/cmd_vel', 10)
        self.get_logger().info("SafetyNode has been started.")

    def scan_callback(self, msg: LaserScan):
        self.safety_stop = False
        
        # Lọc các tia nằm trong khoảng -45 deg (-pi/4) đến +45 deg (pi/4)
        angle_min_filter = -math.pi / 4.0
        angle_max_filter = math.pi / 4.0

        for i, dist in enumerate(msg.ranges):
            # Tính góc của tia quét hiện tại
            angle = msg.angle_min + i * msg.angle_increment
            
            # Chuẩn hóa góc quay về [-pi, pi]
            angle = math.atan2(math.sin(angle), math.cos(angle))

            if angle_min_filter <= angle <= angle_max_filter:
                # Nếu khoảng cách bé hơn khoảng cách an toàn và lớn hơn mức tối thiểu của cảm biến
                if msg.range_min < dist < self.safety_distance:
                    self.safety_stop = True
                    break

    def cmd_callback(self, msg: Twist):
        output_msg = Twist()
        
        if self.safety_stop and msg.linear.x > 0.0:
            # Dừng robot nếu muốn tiến lên trong khi có vật cản trước mặt
            output_msg.linear.x = 0.0
            output_msg.angular.z = 0.0
            self.get_logger().warn("Obstacle ahead! cmd_vel forward command blocked.", throttle_duration_sec=1.0)
        else:
            # Cho phép rẽ tại chỗ hoặc lùi xe để thoát nguy hiểm
            output_msg.linear.x = msg.linear.x
            output_msg.angular.z = msg.angular.z

        self.publisher.publish(output_msg)

def main(args=None):
    rclpy.init(args=args)
    node = SafetyNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
