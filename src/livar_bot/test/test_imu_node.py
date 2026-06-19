import sys
from unittest.mock import MagicMock

# Create Mocks
rclpy_mock = MagicMock()
rclpy_node_mock = MagicMock()
rclpy_mock.node = rclpy_node_mock

sensor_msgs_mock = MagicMock()
sensor_msgs_msg_mock = MagicMock()
sensor_msgs_mock.msg = sensor_msgs_msg_mock

# Inject into sys.modules
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
sys.modules['sensor_msgs'] = sensor_msgs_mock
sys.modules['sensor_msgs.msg'] = sensor_msgs_msg_mock

# Mock ROS Parameter
class MockParameter:
    def __init__(self, name, value):
        self.name = name
        self.value = value

# Mock Node base class
class MockNode:
    def __init__(self, name):
        self.params = {
            'use_mock_i2c': True,
            'i2c_bus': 1,
            'device_address': 0x68,
            'publish_rate': 20.0
        }
        
    def declare_parameter(self, name, default_value):
        self.params[name] = default_value
        return MockParameter(name, default_value)
        
    def get_parameter(self, name):
        return MockParameter(name, self.params.get(name))
        
    def get_logger(self):
        return MagicMock()
        
    def create_publisher(self, msg_type, topic, qos):
        return MagicMock()
        
    def create_timer(self, interval, callback):
        return MagicMock()
        
    def get_clock(self):
        return MagicMock()

# Set Node class in the mock module
rclpy_node_mock.Node = MockNode

# Mock Imu Message
class MockImu:
    class Vector3:
        def __init__(self):
            self.x = 0.0
            self.y = 0.0
            self.z = 0.0
    def __init__(self):
        self.header = MagicMock()
        self.orientation = MagicMock()
        self.angular_velocity = self.Vector3()
        self.linear_acceleration = self.Vector3()
        self.orientation_covariance = [0.0] * 9
        self.angular_velocity_covariance = [0.0] * 9
        self.linear_acceleration_covariance = [0.0] * 9

# Set Imu class in mock module
sensor_msgs_msg_mock.Imu = MockImu

import pytest
from livar_bot.imu_node import IMUNode

def test_imu_readings():
    node = IMUNode(use_mock_i2c=True)
    msg = node.read_sensor_data()
    
    assert msg is not None
    # Mock data should report approx 1g on linear accel Z axis (16384 * scale = 9.80665)
    assert msg.linear_acceleration.z == pytest.approx(9.80665, abs=1e-2)
    assert msg.linear_acceleration.x == pytest.approx(0.0)
    assert msg.angular_velocity.z == pytest.approx(0.0)
