import rclpy
from rclpy.node import Node
from nav_msgs.msg import Odometry
from geometry_msgs.msg import Twist
import math

class MotorOdomNode(Node):
    def __init__(self):
        super().__init__('motor_odom_node')
        
        self.declare_parameter('wheel_base', 0.14)
        self.declare_parameter('max_speed', 0.3)
        self.declare_parameter('odom_rate', 20.0)

        self.wheel_base = self.get_parameter('wheel_base').value
        self.max_speed = self.get_parameter('max_speed').value
        rate = self.get_parameter('odom_rate').value

        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0
        
        self.left_speed = 0.0
        self.right_speed = 0.0
        
        self.last_time = self.get_clock().now()

        # Pub & Sub
        self.cmd_sub = self.create_subscription(
            Twist, '/cmd_vel', self.cmd_callback, 10)
        self.odom_pub = self.create_publisher(Odometry, '/odom', 10)
        
        self.timer = self.create_timer(1.0 / rate, self.timer_callback)
        self.get_logger().info("MotorOdomNode has been started.")

    def cmd_callback(self, msg: Twist) -> None:
        # Chuyển đổi cmd_vel nhận được từ bộ điều khiển thành tốc độ bánh trái/phải thực tế
        v = msg.linear.x
        w = msg.angular.z
        self.left_speed = v - (w * self.wheel_base / 2.0)
        self.right_speed = v + (w * self.wheel_base / 2.0)

    def quaternion_from_euler(self, roll: float, pitch: float, yaw: float) -> list:
        cy = math.cos(yaw * 0.5)
        sy = math.sin(yaw * 0.5)
        cp = math.cos(pitch * 0.5)
        sp = math.sin(pitch * 0.5)
        cr = math.cos(roll * 0.5)
        sr = math.sin(roll * 0.5)

        q = [0.0, 0.0, 0.0, 0.0]
        q[0] = sr * cp * cy - cr * sp * sy
        q[1] = cr * sp * cy + sr * cp * sy
        q[2] = cr * cp * sy - sr * sp * cy
        q[3] = cr * cp * cy + sr * sp * sy
        return q

    def integrate_odom(self, dt: float) -> None:
        v = (self.left_speed + self.right_speed) / 2.0
        w = (self.right_speed - self.left_speed) / self.wheel_base

        self.x += v * math.cos(self.theta) * dt
        self.y += v * math.sin(self.theta) * dt
        self.theta += w * dt

    def timer_callback(self):
        now = self.get_clock().now()
        dt = (now - self.last_time).nanoseconds / 1e9
        self.last_time = now

        if dt <= 0.0:
            return

        self.integrate_odom(dt)

        # Tạo bản tin Odometry
        odom = Odometry()
        odom.header.stamp = now.to_msg()
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_link'

        # Set vị trí
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.position.z = 0.0
        
        q = self.quaternion_from_euler(0.0, 0.0, self.theta)
        odom.pose.pose.orientation.x = q[0]
        odom.pose.pose.orientation.y = q[1]
        odom.pose.pose.orientation.z = q[2]
        odom.pose.pose.orientation.w = q[3]

        # Vận tốc
        v = (self.left_speed + self.right_speed) / 2.0
        w = (self.right_speed - self.left_speed) / self.wheel_base
        odom.twist.twist.linear.x = v
        odom.twist.twist.angular.z = w

        # Gán covariance cao vì không có encoder thực tế (bộ EKF sẽ tin IMU và dữ liệu quét hơn)
        odom.pose.covariance[0] = 0.5
        odom.pose.covariance[7] = 0.5
        odom.pose.covariance[35] = 0.5
        
        odom.twist.covariance[0] = 0.5
        odom.twist.covariance[7] = 0.5
        odom.twist.covariance[35] = 0.5

        self.odom_pub.publish(odom)

def main(args=None):
    rclpy.init(args=args)
    node = MotorOdomNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
