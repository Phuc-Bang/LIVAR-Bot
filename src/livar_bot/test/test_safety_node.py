import sys
from unittest.mock import MagicMock

# Mock ROS2 and Messages
rclpy_mock = MagicMock()
rclpy_node_mock = MagicMock()
rclpy_mock.node = rclpy_node_mock

sensor_msgs_mock = MagicMock()
sensor_msgs_msg_mock = MagicMock()
sensor_msgs_mock.msg = sensor_msgs_msg_mock

geometry_msgs_mock = MagicMock()
geometry_msgs_msg_mock = MagicMock()
geometry_msgs_mock.msg = geometry_msgs_msg_mock

# Inject into sys.modules
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
sys.modules['sensor_msgs'] = sensor_msgs_mock
sys.modules['sensor_msgs.msg'] = sensor_msgs_msg_mock
sys.modules['geometry_msgs'] = geometry_msgs_mock
sys.modules['geometry_msgs.msg'] = geometry_msgs_msg_mock

# Mock ROS base Node
class MockParameter:
    def __init__(self, name, value):
        self.name = name
        self.value = value

class MockNode:
    def __init__(self, name):
        self.params = {'safety_distance': 0.30}
    def declare_parameter(self, name, default_value):
        self.params[name] = default_value
        return MockParameter(name, default_value)
    def get_parameter(self, name):
        return MockParameter(name, self.params.get(name))
    def get_logger(self):
        return MagicMock()
    def create_publisher(self, msg_type, topic, qos):
        return MagicMock()
    def create_subscription(self, msg_type, topic, callback, qos):
        return MagicMock()

# Set Node class in mock module
rclpy_node_mock.Node = MockNode

# Mock LaserScan and Twist Messages
class MockLaserScan:
    def __init__(self):
        self.header = MagicMock()
        self.angle_min = -3.14159  # -180 deg
        self.angle_max = 3.14159   # 180 deg
        self.angle_increment = 3.14159 / 180.0  # 1 deg increment
        self.time_increment = 0.0
        self.scan_time = 0.1
        self.range_min = 0.15
        self.range_max = 12.0
        self.ranges = [5.0] * 360  # Mặc định vật cản xa 5m

class MockTwist:
    class Vector3:
        def __init__(self):
            self.x = 0.0
            self.y = 0.0
            self.z = 0.0
    def __init__(self):
        self.linear = self.Vector3()
        self.angular = self.Vector3()

sensor_msgs_msg_mock.LaserScan = MockLaserScan
geometry_msgs_msg_mock.Twist = MockTwist

import pytest
import math
from livar_bot.safety_node import SafetyNode

def test_safety_node_no_obstacle():
    node = SafetyNode()
    
    # Giả lập vật cản xa 5m
    scan = MockLaserScan()
    node.scan_callback(scan)
    
    # Gửi lệnh tiến lên v = 0.2 m/s
    cmd_in = MockTwist()
    cmd_in.linear.x = 0.2
    
    # Kiểm tra lệnh xuất ra
    node.publisher = MagicMock()
    node.cmd_callback(cmd_in)
    
    # Khi không có vật cản, lệnh đi tới phải được giữ nguyên
    args, kwargs = node.publisher.publish.call_args
    assert args[0].linear.x == 0.2

def test_safety_node_obstacle_front():
    node = SafetyNode()
    
    # Giả lập vật cản trước mặt cách 0.25m (chính diện tương ứng góc 0 rad / index 180)
    scan = MockLaserScan()
    scan.ranges[180] = 0.25
    node.scan_callback(scan)
    
    # Gửi lệnh tiến v = 0.2 m/s
    cmd_in = MockTwist()
    cmd_in.linear.x = 0.2
    
    node.publisher = MagicMock()
    node.cmd_callback(cmd_in)
    
    # Có vật cản gần phía trước: linear.x phải bị chặn về 0.0
    args, kwargs = node.publisher.publish.call_args
    assert args[0].linear.x == 0.0

def test_safety_node_allow_backup():
    node = SafetyNode()
    
    # Giả lập vật cản trước mặt cách 0.25m
    scan = MockLaserScan()
    scan.ranges[180] = 0.25
    node.scan_callback(scan)
    
    # Gửi lệnh lùi v = -0.15 m/s
    cmd_in = MockTwist()
    cmd_in.linear.x = -0.15
    
    node.publisher = MagicMock()
    node.cmd_callback(cmd_in)
    
    # Vật cản ở trước mặt thì VẪN PHẢI CHO PHÉP LÙI để thoát nguy hiểm
    args, kwargs = node.publisher.publish.call_args
    assert args[0].linear.x == -0.15
