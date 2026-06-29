import sys
from unittest.mock import MagicMock

# Mock ROS2 and ROS Messages before imports
rclpy_mock = MagicMock()
rclpy_node_mock = MagicMock()
rclpy_mock.node = rclpy_node_mock

geometry_msgs_mock = MagicMock()
geometry_msgs_msg_mock = MagicMock()
geometry_msgs_mock.msg = geometry_msgs_msg_mock

nav_msgs_mock = MagicMock()
nav_msgs_msg_mock = MagicMock()
nav_msgs_mock.msg = nav_msgs_msg_mock

sensor_msgs_mock = MagicMock()
sensor_msgs_msg_mock = MagicMock()
sensor_msgs_mock.msg = sensor_msgs_msg_mock

std_msgs_mock = MagicMock()
std_msgs_msg_mock = MagicMock()
std_msgs_mock.msg = std_msgs_msg_mock

ament_index_mock = MagicMock()
sys.modules['rclpy'] = rclpy_mock
sys.modules['rclpy.node'] = rclpy_node_mock
sys.modules['geometry_msgs'] = geometry_msgs_mock
sys.modules['geometry_msgs.msg'] = geometry_msgs_msg_mock
sys.modules['nav_msgs'] = nav_msgs_mock
sys.modules['nav_msgs.msg'] = nav_msgs_msg_mock
sys.modules['sensor_msgs'] = sensor_msgs_mock
sys.modules['sensor_msgs.msg'] = sensor_msgs_msg_mock
sys.modules['std_msgs'] = std_msgs_mock
sys.modules['std_msgs.msg'] = std_msgs_msg_mock
sys.modules['ament_index_python'] = ament_index_mock
sys.modules['ament_index_python.packages'] = ament_index_mock.packages

# Mock Duration and Time classes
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

# Base Mock Node
class MockNode:
    def __init__(self, name):
        self.params = {
            'web_dist_path': '',
            'port': 8080,
            'use_mock_ros': True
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
        
    def create_timer(self, interval, callback):
        return MagicMock()

rclpy_node_mock.Node = MockNode

# Mock message definitions
class MockTwist:
    def __init__(self):
        self.linear = MagicMock()
        self.angular = MagicMock()

class MockOccupancyGrid:
    def __init__(self):
        self.info = MagicMock()
        self.data = []

class MockOdometry:
    def __init__(self):
        self.pose = MagicMock()
        self.twist = MagicMock()

class MockImage:
    def __init__(self):
        self.height = 240
        self.width = 320
        self.encoding = 'rgb8'
        self.data = []

class MockLaserScan:
    def __init__(self):
        self.ranges = []
        self.angle_min = 0.0
        self.angle_max = 3.14
        self.angle_increment = 0.1
        self.range_min = 0.1
        self.range_max = 5.0

class MockString:
    def __init__(self):
        self.data = ""

geometry_msgs_msg_mock.Twist = MockTwist
nav_msgs_msg_mock.OccupancyGrid = MockOccupancyGrid
nav_msgs_msg_mock.Odometry = MockOdometry
sensor_msgs_msg_mock.Image = MockImage
sensor_msgs_msg_mock.LaserScan = MockLaserScan
std_msgs_msg_mock.String = MockString

# Now import the testing dependencies and target node
import pytest
from fastapi.testclient import TestClient
from livar_bot.web_node import WebNode, app, latest_telemetry, telemetry_lock


@pytest.fixture
def web_node():
    # Instantiate WebNode (it starts server thread, but we use Mock ROS configuration)
    node = WebNode()
    return node


def test_web_node_initialization(web_node):
    assert web_node.port == 8080 or web_node.port == 8000
    assert web_node.use_mock is True


def test_api_status():
    # base_url host must be "local" — captive_portal_middleware 302-redirects any
    # non-local Host (TestClient defaults to "testserver", which would redirect).
    client = TestClient(app, base_url="http://localhost")
    response = client.get("/api/status")
    assert response.status_code == 200
    
    data = response.json()
    assert "robot_pose" in data
    assert "velocity" in data
    assert "lidar_emergency" in data
    assert "yolo_emergency" in data


def test_api_stream_route_registered():
    # /api/stream returns an *infinite* MJPEG generator. Going through TestClient
    # hangs the suite forever (it waits for the stream to end). Instead verify the
    # route is wired, then exercise the generator directly below.
    paths = {route.path for route in app.routes}
    assert "/api/stream" in paths


def test_mjpeg_generator_yields_frame():
    import asyncio
    from livar_bot.web_node import mjpeg_generator

    async def first_chunk():
        gen = mjpeg_generator()
        try:
            return await gen.__anext__()
        finally:
            await gen.aclose()

    chunk = asyncio.run(first_chunk())
    # Each MJPEG part carries the multipart boundary and a JPEG payload header.
    assert b'--frame' in chunk
    assert b'image/jpeg' in chunk


def test_handle_web_teleop(web_node):
    # Trigger velocity updates via teleop commands
    web_node.handle_web_teleop(0.15, -0.45)
    
    with telemetry_lock:
        assert latest_telemetry["velocity"]["linear"] == 0.15
        assert latest_telemetry["velocity"]["angular"] == -0.45


def test_handle_web_clean(web_node):
    # Toggle clean states
    web_node.handle_web_clean("start")
    with telemetry_lock:
        assert latest_telemetry["is_cleaning"] is True

    web_node.handle_web_clean("stop")
    with telemetry_lock:
        assert latest_telemetry["is_cleaning"] is False
