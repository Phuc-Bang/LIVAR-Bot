import sys
from unittest.mock import MagicMock

# Create mocks
rclpy_mock = MagicMock()
rclpy_node_mock = MagicMock()
rclpy_mock.node = rclpy_node_mock

geometry_msgs_mock = MagicMock()
geometry_msgs_msg_mock = MagicMock()
geometry_msgs_mock.msg = geometry_msgs_msg_mock

# Inject into sys.modules
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
sys.modules['geometry_msgs'] = geometry_msgs_mock
sys.modules['geometry_msgs.msg'] = geometry_msgs_msg_mock

# Mock Parameter class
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
            'use_mock_gpio': True,
            'left_pwm_pin': 12,
            'left_in1_pin': 5,
            'left_in2_pin': 6,
            'right_pwm_pin': 13,
            'right_in1_pin': 7,
            'right_in2_pin': 8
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

# Set the Node class in the mock module
rclpy_node_mock.Node = MockNode

# Mock Twist message class
class MockTwist:
    class Vector3:
        def __init__(self):
            self.x = 0.0
            self.y = 0.0
            self.z = 0.0
            
    def __init__(self):
        self.linear = self.Vector3()
        self.angular = self.Vector3()

# Set the Twist class in the mock module
geometry_msgs_msg_mock.Twist = MockTwist

import pytest
from livar_bot.motor_node import MotorNode

def test_motor_node_kinematics():
    # Setup node with parameters
    node = MotorNode(use_mock_gpio=True)
    
    # Send Twist msg for straight forward
    msg = MockTwist()
    msg.linear.x = 0.15  # Half of max_speed (0.3)
    msg.angular.z = 0.0
    
    node.cmd_vel_callback(msg)
    # Expected output: both speeds are 0.5 (half of 1.0)
    assert node.gpio.left_speed == pytest.approx(0.5)
    assert node.gpio.right_speed == pytest.approx(0.5)
    
    # Send Twist msg to turn left in-place (w = 1.0 rad/s)
    # left wheel: v - w * B / 2 = 0 - 1.0 * 0.14 / 2 = -0.07 m/s
    # right wheel: v + w * B / 2 = 0 + 1.0 * 0.14 / 2 = 0.07 m/s
    # PWM speed mapping: -0.07/0.3 = -0.2333, 0.07/0.3 = 0.2333
    msg = MockTwist()
    msg.linear.x = 0.0
    msg.angular.z = 1.0
    
    node.cmd_vel_callback(msg)
    assert node.gpio.left_speed == pytest.approx(-0.2333, abs=1e-2)
    assert node.gpio.right_speed == pytest.approx(0.2333, abs=1e-2)
