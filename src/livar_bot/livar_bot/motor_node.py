import sys
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from livar_bot.gpio_wrapper import GPIOWrapper

class MotorNode(Node):
    def __init__(self, use_mock_gpio: bool = True):
        # Allow passing mock option for direct testing, default to True in tests
        super().__init__('motor_node')
        
        # Declare parameters
        self.declare_parameter('wheel_base', 0.14)   # m
        self.declare_parameter('max_speed', 0.3)     # m/s
        self.declare_parameter('use_mock_gpio', use_mock_gpio)
        
        # Pins Configuration
        self.declare_parameter('left_pwm_pin', 12)
        self.declare_parameter('left_in1_pin', 5)
        self.declare_parameter('left_in2_pin', 6)
        self.declare_parameter('right_pwm_pin', 13)
        self.declare_parameter('right_in1_pin', 7)
        self.declare_parameter('right_in2_pin', 8)

        self.wheel_base = self.get_parameter('wheel_base').value
        self.max_speed = self.get_parameter('max_speed').value
        use_mock = self.get_parameter('use_mock_gpio').value

        pin_config = {
            'left_pwm': self.get_parameter('left_pwm_pin').value,
            'left_in1': self.get_parameter('left_in1_pin').value,
            'left_in2': self.get_parameter('left_in2_pin').value,
            'right_pwm': self.get_parameter('right_pwm_pin').value,
            'right_in1': self.get_parameter('right_in1_pin').value,
            'right_in2': self.get_parameter('right_in2_pin').value
        }

        self.gpio = GPIOWrapper(pin_config, use_mock=use_mock)
        
        # Subscriber
        self.subscription = self.create_subscription(
            Twist,
            'cmd_vel',
            self.cmd_vel_callback,
            10
        )
        self.get_logger().info("MotorNode has been started.")

    def cmd_vel_callback(self, msg: Twist) -> None:
        v = msg.linear.x
        w = msg.angular.z

        # Calculate individual wheel speeds
        v_left = v - (w * self.wheel_base / 2.0)
        v_right = v + (w * self.wheel_base / 2.0)

        # Map wheel velocity to PWM (-1.0 to 1.0)
        pwm_left = v_left / self.max_speed
        pwm_right = v_right / self.max_speed

        self.gpio.set_motor_speeds(pwm_left, pwm_right)

def main(args=None):
    rclpy.init(args=args)
    # Auto-detect: mock GPIO on Windows (dev), real GPIO on Pi/Linux
    use_mock = sys.platform == 'win32'
    node = MotorNode(use_mock_gpio=use_mock)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.gpio.set_motor_speeds(0.0, 0.0)
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
