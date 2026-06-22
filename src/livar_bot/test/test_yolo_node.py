import sys
from unittest.mock import MagicMock

# Mock ROS2 and Messages
rclpy_mock = MagicMock()
rclpy_node_mock = MagicMock()
rclpy_mock.node = rclpy_node_mock

sensor_msgs_mock = MagicMock()
sensor_msgs_msg_mock = MagicMock()
sensor_msgs_mock.msg = sensor_msgs_msg_mock

std_msgs_mock = MagicMock()
std_msgs_msg_mock = MagicMock()
std_msgs_mock.msg = std_msgs_msg_mock

# Inject into sys.modules
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
sys.modules['sensor_msgs'] = sensor_msgs_mock
sys.modules['sensor_msgs.msg'] = sensor_msgs_msg_mock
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
            'use_mock_yolo': True,
            'model_path': 'yolov11n.pt',
            'publish_rate': 5.0
        }
        self.clock = MagicMock()
        self.clock.now.return_value = MockTime(0)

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
class MockImage:
    def __init__(self):
        self.header = MagicMock()
        self.height = 480
        self.width = 640
        self.encoding = 'rgb8'
        self.is_bigendian = 0
        self.step = 640 * 3
        self.data = [0] * (640 * 480 * 3)

class MockString:
    def __init__(self):
        self.data = ""

sensor_msgs_msg_mock.Image = MockImage
std_msgs_msg_mock.String = MockString

import pytest
import json
from livar_bot.yolo_node import YOLONode

def test_yolo_node_mock_inference():
    # Khởi tạo node ở chế độ Mock
    node = YOLONode(use_mock_yolo=True)
    node.publisher = MagicMock()
    
    # Mock thời gian hiện tại là 10 giây (10 * 1e9 nanoseconds) để bypass throttling
    node.get_clock().now.return_value = MockTime(10 * 1e9)
    
    # Gửi ảnh giả lập
    img = MockImage()
    node.image_callback(img)
    
    # Kiểm tra xem publisher.publish được gọi đúng
    assert node.publisher.publish.called
    
    # Lấy thông điệp đã publish và giải mã JSON
    args, kwargs = node.publisher.publish.call_args
    sent_msg = args[0]
    detections = json.loads(sent_msg.data)
    
    # Kiểm tra các nhãn nhận diện giả lập được định nghĩa trong yolo_node.py
    classes = [d['class'] for d in detections]
    assert 'cable' in classes
    assert 'shoe' in classes
    
    # Test confidence score
    for det in detections:
        assert det['confidence'] > 0.5
