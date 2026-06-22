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

std_msgs_mock = MagicMock()
std_msgs_msg_mock = MagicMock()
std_msgs_mock.msg = std_msgs_msg_mock

# Inject into sys.modules
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
sys.modules['sensor_msgs'] = sensor_msgs_mock
sys.modules['sensor_msgs.msg'] = sensor_msgs_msg_mock
sys.modules['geometry_msgs'] = geometry_msgs_mock
sys.modules['geometry_msgs.msg'] = geometry_msgs_msg_mock
sys.modules['std_msgs'] = std_msgs_mock
sys.modules['std_msgs.msg'] = std_msgs_msg_mock

class MockDuration:
    def __init__(self, nanoseconds):
        self.nanoseconds = int(nanoseconds)

class MockTime:
    def __init__(self, nanoseconds):
        self.nanoseconds = int(nanoseconds)
    def __sub__(self, other):
        return MockDuration(self.nanoseconds - other.nanoseconds)

class MockParameter:
    def __init__(self, name, value):
        self.name = name
        self.value = value

class MockNode:
    def __init__(self, name):
        self.params = {
            'safety_distance': 0.30,
            'slowdown_factor': 0.5,
            'stop_classes': ['cable', 'sock', 'wire'],
            'slow_classes': ['cup', 'shoe', 'slipper', 'toy']
        }
        self.clock = MagicMock()
        self.clock.now.return_value = MockTime(10 * 1e9)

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

    def get_clock(self):
        return self.clock

rclpy_node_mock.Node = MockNode

# Mock Messages
class MockLaserScan:
    def __init__(self):
        self.header = MagicMock()
        self.angle_min = -3.14159  # -180 deg
        self.angle_max = 3.14159   # 180 deg
        self.angle_increment = 3.14159 / 180.0  # 1 deg
        self.time_increment = 0.0
        self.scan_time = 0.1
        self.range_min = 0.15
        self.range_max = 12.0
        self.ranges = [5.0] * 360  # Default far obstacle

class MockTwist:
    class Vector3:
        def __init__(self):
            self.x = 0.0
            self.y = 0.0
            self.z = 0.0
    def __init__(self):
        self.linear = self.Vector3()
        self.angular = self.Vector3()

class MockString:
    def __init__(self):
        self.data = ""

sensor_msgs_msg_mock.LaserScan = MockLaserScan
geometry_msgs_msg_mock.Twist = MockTwist
std_msgs_msg_mock.String = MockString

import pytest
import json
from livar_bot.fusion_decision_node import FusionDecisionNode

def test_fusion_no_obstacle():
    node = FusionDecisionNode()
    node.cmd_pub = MagicMock()

    # Giả lập không vật cản LiDAR
    scan = MockLaserScan()
    node.scan_callback(scan)

    # Giả lập không phát hiện AI
    yolo_msg = MockString()
    yolo_msg.data = json.dumps([])
    node.yolo_callback(yolo_msg)

    # Gửi lệnh tiến v = 0.2 m/s
    cmd_raw = MockTwist()
    cmd_raw.linear.x = 0.2

    node.cmd_raw_callback(cmd_raw)

    # Vận tốc đi thẳng được giữ nguyên
    args, kwargs = node.cmd_pub.publish.call_args
    assert args[0].linear.x == 0.2

def test_fusion_lidar_stop():
    node = FusionDecisionNode()
    node.cmd_pub = MagicMock()

    # Vật cản cách 0.2m chính diện
    scan = MockLaserScan()
    scan.ranges[180] = 0.2
    node.scan_callback(scan)

    cmd_raw = MockTwist()
    cmd_raw.linear.x = 0.2

    node.cmd_raw_callback(cmd_raw)

    # Bị dừng khẩn cấp bởi LiDAR
    args, kwargs = node.cmd_pub.publish.call_args
    assert args[0].linear.x == 0.0

def test_fusion_yolo_danger_stop():
    node = FusionDecisionNode()
    node.cmd_pub = MagicMock()

    # Giả lập phát hiện dây điện (cable) từ AI tại giây thứ 10
    node.get_clock().now.return_value = MockTime(10 * 1e9)
    yolo_msg = MockString()
    yolo_msg.data = json.dumps([
        {"class": "cable", "confidence": 0.85, "bbox": [100, 100, 40, 40]}
    ])
    node.yolo_callback(yolo_msg)

    cmd_raw = MockTwist()
    cmd_raw.linear.x = 0.2

    node.cmd_raw_callback(cmd_raw)

    # Bị dừng khẩn cấp bởi YOLO
    args, kwargs = node.cmd_pub.publish.call_args
    assert args[0].linear.x == 0.0

def test_fusion_yolo_slowdown():
    node = FusionDecisionNode()
    node.cmd_pub = MagicMock()

    # Giả lập phát hiện chiếc giày (shoe) từ AI tại giây thứ 10
    node.get_clock().now.return_value = MockTime(10 * 1e9)
    yolo_msg = MockString()
    yolo_msg.data = json.dumps([
        {"class": "shoe", "confidence": 0.70, "bbox": [150, 150, 50, 50]}
    ])
    node.yolo_callback(yolo_msg)

    cmd_raw = MockTwist()
    cmd_raw.linear.x = 0.2

    node.cmd_raw_callback(cmd_raw)

    # Vận tốc bị giảm đi 50% (factor = 0.5) -> còn 0.1 m/s
    args, kwargs = node.cmd_pub.publish.call_args
    assert args[0].linear.x == 0.1

def test_fusion_allow_backup():
    node = FusionDecisionNode()
    node.cmd_pub = MagicMock()

    # Gặp vật cản nguy hiểm từ cả LiDAR và AI
    scan = MockLaserScan()
    scan.ranges[180] = 0.2
    node.scan_callback(scan)

    node.get_clock().now.return_value = MockTime(10 * 1e9)
    yolo_msg = MockString()
    yolo_msg.data = json.dumps([
        {"class": "cable", "confidence": 0.90, "bbox": [100, 100, 40, 40]}
    ])
    node.yolo_callback(yolo_msg)

    # Lệnh lùi xe v = -0.1 m/s
    cmd_raw = MockTwist()
    cmd_raw.linear.x = -0.1

    node.cmd_raw_callback(cmd_raw)

    # Vẫn cho phép lùi xe để thoát nguy hiểm
    args, kwargs = node.cmd_pub.publish.call_args
    assert args[0].linear.x == -0.1

def test_fusion_yolo_timeout():
    node = FusionDecisionNode()
    node.cmd_pub = MagicMock()

    # Giả lập phát hiện dây điện tại giây thứ 10
    node.get_clock().now.return_value = MockTime(10 * 1e9)
    yolo_msg = MockString()
    yolo_msg.data = json.dumps([
        {"class": "cable", "confidence": 0.90, "bbox": [100, 100, 40, 40]}
    ])
    node.yolo_callback(yolo_msg)

    # Nhận lệnh cmd_vel tại giây thứ 12 (đã quá 1.0 giây timeout)
    node.get_clock().now.return_value = MockTime(12 * 1e9)
    cmd_raw = MockTwist()
    cmd_raw.linear.x = 0.2

    node.cmd_raw_callback(cmd_raw)

    # Do đã bị timeout (> 1.0s), trạng thái yolo_emergency_stop bị xóa,
    # lệnh đi thẳng 0.2 m/s vẫn được truyền đi bình thường
    args, kwargs = node.cmd_pub.publish.call_args
    assert args[0].linear.x == 0.2
