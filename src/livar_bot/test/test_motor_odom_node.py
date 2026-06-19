import sys
from unittest.mock import MagicMock

# Create Mocks
rclpy_mock = MagicMock()
rclpy_node_mock = MagicMock()
rclpy_mock.node = rclpy_node_mock

nav_msgs_mock = MagicMock()
nav_msgs_msg_mock = MagicMock()
nav_msgs_mock.msg = nav_msgs_msg_mock

geometry_msgs_mock = MagicMock()
geometry_msgs_msg_mock = MagicMock()
geometry_msgs_mock.msg = geometry_msgs_msg_mock

# Inject into sys.modules
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
sys.modules['nav_msgs'] = nav_msgs_mock
sys.modules['nav_msgs.msg'] = nav_msgs_msg_mock
sys.modules['geometry_msgs'] = geometry_msgs_mock
sys.modules['geometry_msgs.msg'] = geometry_msgs_msg_mock

# Mock ROS Parameter
class MockParameter:
    def __init__(self, name, value):
        self.name = name
        self.value = value

# Mock Node base class
class MockNode:
    def __init__(self, name):
        self.params = {
            'wheel_base': 0.14,
            'max_speed': 0.3,
            'odom_rate': 20.0
        }
        
    def declare_parameter(self, name, default_value):
        self.params[name] = default_value
        return MockParameter(name, default_value)
        
    def get_parameter(self, name):
        return MockParameter(name, self.params.get(name))
        
    def get_logger(self):
        return MagicMock()
        
    def create_subscription(self, msg_type, topic, callback, qos):
        return MagicMock()
        
    def create_publisher(self, msg_type, topic, qos):
        return MagicMock()
        
    def create_timer(self, interval, callback):
        return MagicMock()
        
    def get_clock(self):
        clock = MagicMock()
        # Set to_msg() to return mock message
        clock.now().to_msg.return_value = MagicMock()
        return clock

# Set Node class in mock module
rclpy_node_mock.Node = MockNode

# Mock Odometry Message
class MockOdometry:
    class PoseWithCovariance:
        class Pose:
            class Point:
                def __init__(self):
                    self.x = 0.0
                    self.y = 0.0
                    self.z = 0.0
            class Quaternion:
                def __init__(self):
                    self.x = 0.0
                    self.y = 0.0
                    self.z = 0.0
                    self.w = 1.0
            def __init__(self):
                self.position = self.Point()
                self.orientation = self.Quaternion()
        def __init__(self):
            self.pose = self.Pose()
            self.covariance = [0.0] * 36
            
    class TwistWithCovariance:
        class Twist:
            class Vector3:
                def __init__(self):
                    self.x = 0.0
                    self.y = 0.0
                    self.z = 0.0
            def __init__(self):
                self.linear = self.Vector3()
                self.angular = self.Vector3()
        def __init__(self):
            self.twist = self.Twist()
            self.covariance = [0.0] * 36
            
    def __init__(self):
        self.header = MagicMock()
        self.child_frame_id = ''
        self.pose = self.PoseWithCovariance()
        self.twist = self.TwistWithCovariance()

# Set Odometry in mock module
nav_msgs_msg_mock.Odometry = MockOdometry

# Mock Twist Message
class MockTwist:
    class Vector3:
        def __init__(self):
            self.x = 0.0
            self.y = 0.0
            self.z = 0.0
    def __init__(self):
        self.linear = self.Vector3()
        self.angular = self.Vector3()

# Set Twist in mock module
geometry_msgs_msg_mock.Twist = MockTwist

import pytest
import math
from livar_bot.motor_odom_node import MotorOdomNode

def test_odom_integration():
    node = MotorOdomNode()
    
    # Giả lập đi thẳng v = 0.15 m/s trong dt = 1.0 giây
    node.left_speed = 0.15
    node.right_speed = 0.15
    
    node.integrate_odom(1.0)
    
    # x = v * dt = 0.15, y = 0, theta = 0
    assert node.x == pytest.approx(0.15)
    assert node.y == pytest.approx(0.0)
    assert node.theta == pytest.approx(0.0)

    # Giả lập rẽ w = pi/2 trong dt = 1.0 giây
    # v_left = -0.1099, v_right = 0.1099
    # delta_theta = (v_right - v_left) / B = 0.2198 / 0.14 = 1.57 rad ~ pi/2
    node.left_speed = -0.1099
    node.right_speed = 0.1099
    
    node.integrate_odom(1.0)
    assert node.theta == pytest.approx(math.pi/2, abs=0.1)
