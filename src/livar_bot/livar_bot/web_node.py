import os
import sys
import io
import json
import time
import math
import zipfile
import threading
import asyncio
import hashlib
from typing import Set, Dict, Any, List

try:
    import rclpy
    from rclpy.node import Node
    from rclpy.action import ActionClient
    from rclpy.qos import QoSProfile, DurabilityPolicy
    from geometry_msgs.msg import Twist, PoseStamped, PoseWithCovarianceStamped
    from nav_msgs.msg import OccupancyGrid, Odometry, Path
    from sensor_msgs.msg import Image, LaserScan
    from std_msgs.msg import String, Bool
    from nav2_msgs.action import NavigateToPose
    from tf2_ros import TransformException, Buffer, TransformListener
    ROS_AVAILABLE = True
except ImportError:
    ROS_AVAILABLE = False
    class QoSProfile:
        def __init__(self, *args, **kwargs): pass
    class DurabilityPolicy:
        TRANSIENT_LOCAL = 1
    class TransformException(Exception): pass
    class Buffer:
        def __init__(self, *args, **kwargs): pass
    class TransformListener:
        def __init__(self, *args, **kwargs): pass
    
    # Fake ROS Node class fallback for Windows standalone development
    class Node:
        def __init__(self, name):
            self._params = {}
            
        def declare_parameter(self, name, default_value):
            class Param:
                value = default_value
            self._params[name] = Param()
            return self._params[name]
            
        def get_parameter(self, name):
            class Param:
                value = None
            return self._params.get(name, Param())
            
        def get_logger(self):
            class FakeLogger:
                def info(self, msg): print(f"[INFO] {msg}")
                def warn(self, msg): print(f"[WARN] {msg}")
                def error(self, msg): print(f"[ERROR] {msg}")
            return FakeLogger()
            
        def create_publisher(self, msg_type, topic, qos):
            class FakePub:
                def publish(self, msg): pass
            return FakePub()
            
        def create_subscription(self, msg_type, topic, callback, qos):
            return None
            
        def create_timer(self, interval, callback):
            def run_timer():
                while True:
                    time.sleep(interval)
                    try:
                        callback()
                    except Exception as e:
                        print(f"Timer error: {e}")
            t = threading.Thread(target=run_timer, daemon=True)
            t.start()
            return t
            
    class Twist: pass
    class PoseStamped: pass
    class PoseWithCovarianceStamped: pass
    class OccupancyGrid: pass
    class Odometry: pass
    class Path: pass
    class Image: pass
    class LaserScan: pass
    class String: pass
    class Bool: pass
    class NavigateToPose: pass
    class ActionClient:
        def __init__(self, *args, **kwargs): pass
        def wait_for_server(self, *args, **kwargs): return False
        def server_is_ready(self, *args, **kwargs): return False
        def send_goal_async(self, *args, **kwargs): return None

# slam_toolbox save/serialize services — imported riêng để nếu chưa cài
# slam_toolbox thì KHÔNG vô hiệu toàn bộ ROS (chỉ tắt tính năng lưu map).
try:
    from slam_toolbox.srv import SaveMap as SlamSaveMap, SerializePoseGraph
    SLAM_SRV_AVAILABLE = True
except Exception:
    SLAM_SRV_AVAILABLE = False

# FastAPI and Uvicorn imports
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.responses import StreamingResponse, FileResponse, RedirectResponse, Response
from pydantic import BaseModel
import subprocess

# OpenCV for image processing
import cv2
import numpy as np

# Global variables for sharing data between ROS2 and FastAPI thread
telemetry_lock = threading.Lock()
latest_telemetry: Dict[str, Any] = {
    "robot_pose": {"x": 0.0, "y": 0.0, "theta": 0.0},
    "velocity": {"linear": 0.0, "angular": 0.0},
    "lidar_emergency": False,
    "yolo_emergency": False,
    "yolo_detections": [],
    "lidar_scan": [],
    "cpu_temp": 42.0,
    "battery_level": 98,
    "is_cleaning": False,
    "tf_tree": {},
    # Trạng thái định vị từ relocalization_node (/localization_status "state:score")
    "localization": {"state": "unknown", "score": 0.0},
    # Nav2 action server (navigate_to_pose) có sẵn sàng không — dashboard dùng để
    # disable nút click-to-go ở Mức 1 (chỉ SLAM, chưa launch Nav2).
    "nav2_ready": False
}

latest_map: Dict[str, Any] = {
    "map_data": [],
    "map_info": None
}

latest_nav_path: List[Dict[str, float]] = []

# Most recent navigation goal + its lifecycle status, mirrored to every client so a
# late-joining dashboard still sees the active goal and where the robot is heading.
latest_nav_goal: Dict[str, Any] = None  # {"x", "y", "theta"} or None
latest_nav_status: str = "idle"          # idle | active | succeeded | failed | canceled

latest_camera_frame: bytes = b''
websocket_clients: Set[WebSocket] = set()

# Reference to the uvicorn asyncio loop, captured at startup.
# ROS2 callbacks run in the main (rclpy.spin) thread, which is NOT the uvicorn
# loop's thread — so they must hand coroutines to this loop explicitly.
server_loop: Any = None

# Resolve web dist path at import time (before any route registration)
def _resolve_dist_path() -> str:
    current_dir = os.path.dirname(os.path.abspath(__file__))
    try:
        from ament_index_python.packages import get_package_share_directory
        p = os.path.join(get_package_share_directory('livar_bot'), 'web', 'dist')
        if os.path.exists(p):
            return p
    except Exception:
        pass
    dev = os.path.abspath(os.path.join(current_dir, '..', '..', '..', 'web', 'dist'))
    return dev if os.path.exists(dev) else ''

WEB_DIST = _resolve_dist_path()

# Initialize FastAPI App
app = FastAPI(title="LIVAR-Bot API Gateway")

# Captive Portal Redirect Middleware
@app.middleware("http")
async def captive_portal_middleware(request: Request, call_next):
    host = request.headers.get("host", "")
    path = request.url.path
    
    # Helper to check if host is a local name or any raw IP address (IPv4)
    h_clean = host.split(':')[0]
    is_ip = False
    parts = h_clean.split('.')
    if len(parts) == 4 and all(p.isdigit() for p in parts):
        is_ip = True
        
    is_local = (
        is_ip or 
        h_clean == "localhost" or 
        h_clean == "127.0.0.1" or 
        h_clean.endswith(".local") or 
        h_clean.endswith(".lan")
    )
    
    if not is_local:
        # Redirect all external domains (like captive.apple.com, connectivitycheck.gstatic.com) to our index page
        return RedirectResponse(url="http://192.168.4.1:8000/", status_code=302)
        
    # Also handle standard connection test paths if they hit 192.168.4.1
    test_paths = ["/hotspot-detect.html", "/generate_204", "/connecttest.txt", "/ncsi.txt"]
    if any(p in path for p in test_paths):
        return RedirectResponse(url="http://192.168.4.1:8000/", status_code=302)
        
    return await call_next(request)

from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static file routes registered at module level so Starlette sees them before startup
@app.get("/", include_in_schema=False)
async def serve_index():
    if WEB_DIST:
        idx = os.path.join(WEB_DIST, "index.html")
        if os.path.exists(idx):
            return FileResponse(idx)
    return {"message": "LIVAR-Bot API Running. Web UI not built."}

@app.get("/assets/{filename:path}", include_in_schema=False)
async def serve_assets(filename: str):
    if WEB_DIST:
        fp = os.path.join(WEB_DIST, "assets", filename)
        if os.path.exists(fp):
            return FileResponse(fp)
    raise HTTPException(status_code=404, detail="Not found")

# Frame generator for MJPEG stream
async def mjpeg_generator():
    global latest_camera_frame
    while True:
        if latest_camera_frame:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + latest_camera_frame + b'\r\n')
        else:
            # Generate black placeholder frame
            img = np.zeros((240, 320, 3), dtype=np.uint8)
            cv2.putText(img, "No Camera Signal", (40, 120), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
            _, jpeg = cv2.imencode('.jpg', img)
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + jpeg.tobytes() + b'\r\n')
        await asyncio.sleep(0.1) # 10Hz stream

@app.get("/api/stream")
async def video_stream():
    return StreamingResponse(
        mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame"
    )

@app.get("/api/status")
async def get_status():
    with telemetry_lock:
        return latest_telemetry


def _maps_dir() -> str:
    return os.path.join(os.path.expanduser("~"), "maps")


def _safe_map_name(name: str) -> str:
    return "".join(c for c in name if c.isalnum() or c in ("_", "-"))


@app.get("/api/maps")
async def list_maps():
    """Liệt kê các map đã lưu (mỗi map = 1 file .yaml) trong ~/maps."""
    d = _maps_dir()
    maps = []
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".yaml"):
                maps.append(f[:-5])
    return {"maps": maps, "dir": d}


@app.get("/api/map/download")
async def download_map(name: str):
    """Đóng gói map (.yaml/.pgm/.posegraph/.data/.png) thành .zip để tải về máy tính."""
    safe = _safe_map_name(name)
    if not safe:
        raise HTTPException(status_code=400, detail="Tên map không hợp lệ")
    d = _maps_dir()
    exts = [".yaml", ".pgm", ".png", ".posegraph", ".data"]
    files = [os.path.join(d, safe + e) for e in exts]
    files = [f for f in files if os.path.exists(f)]
    if not files:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy map '{safe}' trong {d}")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, arcname=os.path.basename(f))
    buf.seek(0)
    return Response(
        content=buf.read(),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{safe}.zip"'},
    )

@app.delete("/api/map")
async def delete_map(name: str):
    """Xóa map đã lưu (.yaml/.pgm/.posegraph/.data/.png) khỏi ~/maps."""
    safe = _safe_map_name(name)
    if not safe:
        raise HTTPException(status_code=400, detail="Tên map không hợp lệ")
    d = _maps_dir()
    exts = [".yaml", ".pgm", ".png", ".posegraph", ".data"]
    files = [os.path.join(d, safe + e) for e in exts]
    files = [f for f in files if os.path.exists(f)]
    if not files:
        raise HTTPException(status_code=404, detail=f"Không tìm thấy map '{safe}' trong {d}")
    for f in files:
        os.remove(f)
    return {"ok": True, "deleted": [os.path.basename(f) for f in files]}


class WifiConnectRequest(BaseModel):
    ssid: str
    password: str

def run_wifi_connect(ssid: str, password: str):
    if sys.platform == 'win32':
        print(f"[Mock] Connecting to Wi-Fi SSID: {ssid}, PASS: {password}")
        time.sleep(3)
        return True, "192.168.1.123"
        
    try:
        # 1. Back up current netplan config
        subprocess.run(["sudo", "cp", "/etc/netplan/50-cloud-init.yaml", "/tmp/netplan_backup.yaml"], check=True)
        
        # 2. Write temp netplan config for client mode
        test_yaml = f"""network:
  version: 2
  ethernets:
    eth0:
      optional: true
      dhcp4: true
  wifis:
    wlan0:
      optional: true
      dhcp4: true
      access-points:
        "{ssid}":
          auth:
            key-management: "psk"
            password: "{password}"
"""
        with open("/tmp/netplan_test.yaml", "w") as f:
            f.write(test_yaml)
            
        # 3. Stop AP services
        subprocess.run(["sudo", "systemctl", "stop", "hostapd", "dnsmasq"])
        
        # 4. Apply temp netplan config
        subprocess.run(["sudo", "cp", "/tmp/netplan_test.yaml", "/etc/netplan/50-cloud-init.yaml"], check=True)
        subprocess.run(["sudo", "chmod", "600", "/etc/netplan/50-cloud-init.yaml"], check=True)
        subprocess.run(["sudo", "netplan", "apply"])
        
        # 5. Wait up to 15 seconds to see if wlan0 gets an IPv4 address
        success = False
        ip_addr = ""
        for _ in range(15):
            res = subprocess.run(["ip", "-4", "addr", "show", "wlan0"], capture_output=True, text=True)
            for line in res.stdout.splitlines():
                if "inet " in line:
                    parts = line.strip().split()
                    if len(parts) > 1:
                        ip_addr = parts[1].split('/')[0]
                        success = True
                        break
            if success:
                break
            time.sleep(1)
            
        if success:
            print(f"SUCCESS: Connected to Wi-Fi. IP is {ip_addr}")
            subprocess.run(["sudo", "systemctl", "disable", "hostapd", "dnsmasq"])
            subprocess.run(["rm", "-f", "/tmp/netplan_backup.yaml", "/tmp/netplan_test.yaml"])
            return True, ip_addr
        else:
            print("FAILED: Restoring AP mode...")
            subprocess.run(["sudo", "cp", "/tmp/netplan_backup.yaml", "/etc/netplan/50-cloud-init.yaml"], check=True)
            subprocess.run(["sudo", "netplan", "apply"])
            subprocess.run(["sudo", "systemctl", "start", "hostapd", "dnsmasq"])
            return False, ""
    except Exception as e:
        print(f"Wi-Fi connect error: {e}")
        try:
            if os.path.exists("/tmp/netplan_backup.yaml"):
                subprocess.run(["sudo", "cp", "/tmp/netplan_backup.yaml", "/etc/netplan/50-cloud-init.yaml"])
                subprocess.run(["sudo", "netplan", "apply"])
            subprocess.run(["sudo", "systemctl", "start", "hostapd", "dnsmasq"])
        except:
            pass
        return False, ""

@app.post("/api/wifi/connect")
async def wifi_connect(req: WifiConnectRequest):
    def worker():
        run_wifi_connect(req.ssid, req.password)
        
    t = threading.Thread(target=worker, daemon=True)
    t.start()
    
    return {"status": "connecting", "message": "Robot is connecting. AP will turn off temporarily. If connection fails, AP will restart in 15 seconds."}

@app.websocket("/api/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    websocket_clients.add(websocket)
    
    # Send the latest map immediately on connection
    try:
        if latest_map["map_info"]:
            await websocket.send_json({
                "type": "map",
                "map_data": latest_map["map_data"],
                "map_info": latest_map["map_info"]
            })
        if latest_nav_path:
            await websocket.send_json({
                "type": "nav_path",
                "path": latest_nav_path
            })
        await websocket.send_json({
            "type": "nav_status",
            "status": latest_nav_status,
            "goal": latest_nav_goal,
        })
    except Exception as e:
        print(f"Error sending initial data to client: {e}")
        
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            
            if msg.get("type") == "teleop":
                linear = float(msg.get("linear", 0.0))
                angular = float(msg.get("angular", 0.0))
                
                # Retrieve the active WebNode instance to publish command
                node = WebNode.get_instance()
                if node:
                    node.handle_web_teleop(linear, angular)
                    
            elif msg.get("type") == "clean":
                action = msg.get("action", "stop")
                node = WebNode.get_instance()
                if node:
                    node.handle_web_clean(action)

            elif msg.get("type") == "nav_goal":
                node = WebNode.get_instance()
                if node:
                    node.handle_nav_goal(
                        float(msg.get("x", 0.0)),
                        float(msg.get("y", 0.0)),
                        float(msg.get("theta", 0.0)),
                    )

            elif msg.get("type") == "nav_cancel":
                node = WebNode.get_instance()
                if node:
                    node.handle_nav_cancel()

            elif msg.get("type") == "save_map":
                node = WebNode.get_instance()
                if node:
                    node.handle_save_map(str(msg.get("name", "")))

            elif msg.get("type") == "init_pose":
                node = WebNode.get_instance()
                if node:
                    node.handle_set_initial_pose(
                        float(msg.get("x", 0.0)),
                        float(msg.get("y", 0.0)),
                        float(msg.get("theta", 0.0)),
                    )

    except WebSocketDisconnect:
        websocket_clients.remove(websocket)
    except Exception as e:
        print(f"WebSocket error: {e}")
        if websocket in websocket_clients:
            websocket_clients.remove(websocket)


# Task to broadcast telemetry to all WebSocket clients at 10Hz
async def telemetry_broadcaster():
    while True:
        if websocket_clients:
            with telemetry_lock:
                telemetry_copy = dict(latest_telemetry)
            
            # Create json payload
            payload = {
                "type": "telemetry",
                **telemetry_copy
            }
            
            # Broadcast to all clients
            dead_clients = set()
            for client in websocket_clients:
                try:
                    await client.send_json(payload)
                except Exception:
                    dead_clients.add(client)
            
            for client in dead_clients:
                if client in websocket_clients:
                    websocket_clients.remove(client)
                    
        await asyncio.sleep(0.1) # 10Hz

# Start background loops inside FastAPI startup
@app.on_event("startup")
async def startup_event():
    global server_loop
    # Capture the uvicorn event loop so ROS2 callbacks (other thread) can schedule
    # coroutines onto it via run_coroutine_threadsafe.
    server_loop = asyncio.get_running_loop()
    asyncio.create_task(telemetry_broadcaster())


class WebNode(Node):
    _instance = None

    @classmethod
    def get_instance(cls):
        return cls._instance

    def __init__(self):
        super().__init__('web_node')
        WebNode._instance = self
        
        # Declare parameters
        self.declare_parameter('port', 8000)
        self.declare_parameter('use_mock_ros', True)
        
        try:
            self.port = int(self.get_parameter('port').value)
        except Exception:
            self.port = 8000
            
        use_mock_val = self.get_parameter('use_mock_ros').value
        if isinstance(use_mock_val, str):
            self.use_mock = (use_mock_val.lower() == 'true')
        else:
            self.use_mock = bool(use_mock_val)
        
        # Target velocity variables
        self.target_linear = 0.0
        self.target_angular = 0.0
        self.is_cleaning = False
        self._last_map_hash = None  # md5 hex digest; skip broadcast when identical
        
        # Command queue for thread-safe execution of ROS2 calls from WebSocket thread
        import queue
        self.cmd_queue = queue.Queue()
        self.create_timer(0.02, self.process_cmd_queue)
        
        self.get_logger().info(f"Serving static files from: {WEB_DIST or 'not found'}")

        # Setup ROS2 publishers & subscribers
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel_raw', 10)
        self.auto_clean_pub = self.create_publisher(Bool, '/auto_clean', 10)
        
        if not self.use_mock:
            map_qos = QoSProfile(
                depth=1,
                durability=DurabilityPolicy.TRANSIENT_LOCAL
            )
            self.map_sub = self.create_subscription(OccupancyGrid, '/map', self.map_callback, map_qos)
            self.odom_sub = self.create_subscription(Odometry, '/odometry/filtered', self.odom_callback, 10)
            self.camera_sub = self.create_subscription(Image, '/camera/image_raw', self.camera_callback, 10)
            self.yolo_sub = self.create_subscription(String, '/yolo_detections', self.yolo_callback, 10)
            self.scan_sub = self.create_subscription(LaserScan, '/scan', self.scan_callback, 10)
            self.plan_sub = self.create_subscription(Path, '/plan', self.plan_callback, 10)
            # Trạng thái định vị từ relocalization_node
            self.loc_status_sub = self.create_subscription(
                String, '/localization_status', self.loc_status_callback, 10)
            # Nav2 goal client — lets the dashboard dispatch a navigation goal by
            # clicking the map (same action RViz's "2D Goal Pose" drives).
            self.nav_action_client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
            self._nav_goal_handle = None

            # Đặt pose ban đầu cho AMCL (tương đương "2D Pose Estimate" của RViz)
            self.initialpose_pub = self.create_publisher(
                PoseWithCovarianceStamped, '/initialpose', 10)

            # Service client lưu map (slam_toolbox): .pgm/.yaml + .posegraph (resume)
            if SLAM_SRV_AVAILABLE:
                self.save_map_client = self.create_client(SlamSaveMap, '/slam_toolbox/save_map')
                self.serialize_client = self.create_client(SerializePoseGraph, '/slam_toolbox/serialize_map')
            
            # TF Listener
            self.tf_buffer = Buffer()
            self.tf_listener = TransformListener(self.tf_buffer, self)
            self.last_tf_error = ""
            self.last_diag_errors = {}
            # Timer to check TF diagnostics (1Hz)
            self.create_timer(1.0, self.update_tf_diagnostics)
            # Timer to update robot pose from TF (10Hz)
            self.create_timer(0.1, self.update_robot_pose_from_tf)
            # Timer to check Nav2 action server availability (1Hz) — không blocking
            self.create_timer(1.0, self.update_nav2_ready)

            self.get_logger().info("WebNode initialized in REAL ROS2 mode.")
        else:
            self.get_logger().info("WebNode initialized in MOCK ROS2 simulation mode.")
            # Set up mock map data
            self.init_mock_map()
            # Start simulated update timer (20Hz)
            self.create_timer(0.05, self.mock_update_loop)

        # Start FastAPI Uvicorn Server in a separate daemon thread
        self.server_thread = threading.Thread(
            target=self.run_uvicorn,
            args=(self.port,),
            daemon=True
        )
        self.server_thread.start()

    def process_cmd_queue(self):
        while not self.cmd_queue.empty():
            try:
                task = self.cmd_queue.get_nowait()
                task()
            except Exception as e:
                self.get_logger().error(f"Error executing queued command: {e}")

    def run_uvicorn(self, port: int):
        self.get_logger().info(f"Starting FastAPI Web Server on port {port}...")
        try:
            uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
        except Exception as e:
            self.get_logger().error(f"Failed to start FastAPI server: {e}")

    def update_tf_diagnostics(self):
        if self.use_mock:
            return
            
        frames = [
            ("map", "odom", "map_to_odom"),
            ("odom", "base_footprint", "odom_to_base_footprint"),
            ("base_footprint", "base_link", "base_footprint_to_base_link"),
            ("base_link", "laser_frame", "base_link_to_laser_frame"),
            ("base_link", "imu_link", "base_link_to_imu_link")
        ]
        
        tf_status = {}
        for parent, child, key in frames:
            try:
                # Lookup latest transform
                trans = self.tf_buffer.lookup_transform(parent, child, rclpy.time.Time())
                x = trans.transform.translation.x
                y = trans.transform.translation.y
                z = trans.transform.translation.z
                tf_status[key] = f"Active (xyz: {x:.2f}, {y:.2f}, {z:.2f})"
                if key in self.last_diag_errors:
                    self.get_logger().info(f"TF Connection [{parent} -> {child}] is now ACTIVE.")
                    self.last_diag_errors.pop(key)
            except Exception as e:
                err_msg = str(e)
                tf_status[key] = "Offline"
                if self.last_diag_errors.get(key) != err_msg:
                    self.get_logger().warn(f"TF Connection [{parent} -> {child}] is OFFLINE: {err_msg}")
                    self.last_diag_errors[key] = err_msg
                
        with telemetry_lock:
            latest_telemetry["tf_tree"] = tf_status

    def update_robot_pose_from_tf(self):
        if self.use_mock:
            return
            
        try:
            # Lookup robot location (base_footprint) relative to map
            target_frame = "base_footprint"
            # Fallback to base_link if base_footprint doesn't exist
            if not self.tf_buffer.can_transform("map", target_frame, rclpy.time.Time(), timeout=rclpy.duration.Duration(seconds=0.1)):
                target_frame = "base_link"
                
            trans = self.tf_buffer.lookup_transform("map", target_frame, rclpy.time.Time())
            
            x = trans.transform.translation.x
            y = trans.transform.translation.y
            
            # Extract yaw from quaternion
            q = trans.transform.rotation
            siny_cosp = 2 * (q.w * q.z + q.x * q.y)
            cosy_cosp = 1 - 2 * (q.y * q.y + q.z * q.z)
            yaw = math.atan2(siny_cosp, cosy_cosp)
            
            with telemetry_lock:
                latest_telemetry["robot_pose"]["x"] = x
                latest_telemetry["robot_pose"]["y"] = y
                latest_telemetry["robot_pose"]["theta"] = yaw
            if self.last_tf_error:
                self.get_logger().info(f"Successfully tracking robot pose on frame: {target_frame}")
                self.last_tf_error = ""
        except Exception as e:
            err_msg = str(e)
            if self.last_tf_error != err_msg:
                self.get_logger().error(f"Cannot update robot pose from TF: {err_msg}")
                self.last_tf_error = err_msg

    # --- Real ROS2 Callbacks ---
    def map_callback(self, msg: OccupancyGrid):
        global latest_map
        data = list(msg.data)

        # Compute checksum to skip broadcasting when map hasn't actually changed —
        # slam_toolbox may re-publish with identical data at 1-2Hz.
        # Values are -1..100; offset by +1 to fit in byte 0..255.
        try:
            safe_bytes = bytes((np.array(data, dtype=np.int8) + 1).astype(np.uint8))
            data_hash = hashlib.md5(safe_bytes).hexdigest()
        except Exception as e:
            self.get_logger().error(f"Error hashing map data: {e}")
            return
        if data_hash == self._last_map_hash:
            return
        self._last_map_hash = data_hash

        latest_map["map_data"] = data
        latest_map["map_info"] = {
            "resolution": msg.info.resolution,
            "width": msg.info.width,
            "height": msg.info.height,
            "origin_x": msg.info.origin.position.x,
            "origin_y": msg.info.origin.position.y,
            "origin_theta": 0.0 # Standard flat orientation
        }
        # Push update immediately over websocket if active
        payload = {
            "type": "map",
            "map_data": latest_map["map_data"],
            "map_info": latest_map["map_info"]
        }
        self.broadcast_message_async(payload)

    def odom_callback(self, msg: Odometry):
        global latest_telemetry
        with telemetry_lock:
            # Update current velocities from Odometry
            latest_telemetry["velocity"]["linear"] = msg.twist.twist.linear.x
            latest_telemetry["velocity"]["angular"] = msg.twist.twist.angular.z

    def camera_callback(self, msg: Image):
        global latest_camera_frame
        try:
            # Handle standard raw image formats
            height, width = msg.height, msg.width
            if msg.encoding in ['bgr8', 'rgb8']:
                channels = 3
                np_arr = np.array(msg.data, dtype=np.uint8).reshape((height, width, channels))
                if msg.encoding == 'rgb8':
                    np_arr = cv2.cvtColor(np_arr, cv2.COLOR_RGB2BGR)
                _, jpeg = cv2.imencode('.jpg', np_arr)
                latest_camera_frame = jpeg.tobytes()
        except Exception as e:
            self.get_logger().error(f"Error encoding ROS Image to JPEG: {e}")

    def yolo_callback(self, msg: String):
        global latest_telemetry
        try:
            detections = json.loads(msg.data)
            with telemetry_lock:
                latest_telemetry["yolo_detections"] = detections
                
                # Check for high-risk YOLO emergency stop objects
                danger_classes = ["cat", "dog", "shoes", "cable", "shoe", "socks", "wire"]
                yolo_stop = any(det["class"].lower() in danger_classes for det in detections)
                latest_telemetry["yolo_emergency"] = yolo_stop
        except Exception as e:
            self.get_logger().error(f"Error parsing YOLO detections json: {e}")

    def scan_callback(self, msg: LaserScan):
        global latest_telemetry
        # Compute LiDAR scan 2D coordinates for displaying on frontend
        points = []
        angle = msg.angle_min
        
        # Downsample LiDAR rays for network efficiency (draw max 36 rays)
        step = max(1, len(msg.ranges) // 36)
        
        # Check for LiDAR emergency stop condition (< 30cm at front -90 to +90 degrees)
        lidar_stop = False
        
        for i in range(0, len(msg.ranges), step):
            r = msg.ranges[i]
            if msg.range_min < r < msg.range_max:
                curr_angle = angle + i * msg.angle_increment
                # Calculate coordinates relative to robot base
                px = r * math.cos(curr_angle)
                py = r * math.sin(curr_angle)
                points.append({"x": px, "y": py})
                
                # Safety checks
                if abs(curr_angle) < math.pi / 2 and r < 0.18:
                    lidar_stop = True
            
        with telemetry_lock:
            latest_telemetry["lidar_scan"] = points
            latest_telemetry["lidar_emergency"] = lidar_stop

    def plan_callback(self, msg: Path):
        global latest_nav_path
        # Downsample path to at most 200 points for network efficiency
        poses = msg.poses
        step = max(1, len(poses) // 200)
        latest_nav_path = [
            {"x": p.pose.position.x, "y": p.pose.position.y}
            for p in poses[::step]
        ]
        self.broadcast_message_async({
            "type": "nav_path",
            "path": latest_nav_path
        })

    # --- Navigation goal (Nav2 action client) ---
    def update_nav2_ready(self):
        # wait_for_server(timeout_sec=0) chỉ kiểm tra discovery hiện có, không block.
        ready = self.nav_action_client.server_is_ready()
        with telemetry_lock:
            latest_telemetry["nav2_ready"] = ready

    def _broadcast_nav_status(self):
        self.broadcast_message_async({
            "type": "nav_status",
            "status": latest_nav_status,
            "goal": latest_nav_goal,
        })

    def handle_nav_goal(self, x: float, y: float, theta: float):
        self.cmd_queue.put(lambda: self._handle_nav_goal_sync(x, y, theta))

    def handle_nav_cancel(self):
        self.cmd_queue.put(lambda: self._handle_nav_cancel_sync())

    def handle_save_map(self, name: str):
        self.cmd_queue.put(lambda: self._handle_save_map_sync(name))

    def handle_set_initial_pose(self, x: float, y: float, theta: float):
        self.cmd_queue.put(lambda: self._handle_set_initial_pose_sync(x, y, theta))

    def handle_web_teleop(self, linear: float, angular: float):
        self.cmd_queue.put(lambda: self._handle_web_teleop_sync(linear, angular))

    def handle_web_clean(self, action: str):
        self.cmd_queue.put(lambda: self._handle_web_clean_sync(action))

    def _handle_nav_goal_sync(self, x: float, y: float, theta: float):
        global latest_nav_goal, latest_nav_status
        latest_nav_goal = {"x": x, "y": y, "theta": theta}

        if self.use_mock or not ROS_AVAILABLE:
            latest_nav_status = "active"
            self._broadcast_nav_status()
            self.get_logger().info(f"[mock] nav_goal ({x:.2f}, {y:.2f}, {theta:.2f})")
            return

        if not self.nav_action_client.wait_for_server(timeout_sec=2.0):
            latest_nav_status = "failed"
            self._broadcast_nav_status()
            self.get_logger().error("navigate_to_pose action server unavailable")
            return

        goal = NavigateToPose.Goal()
        pose = PoseStamped()
        pose.header.frame_id = "map"
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = x
        pose.pose.position.y = y
        # yaw (theta) -> quaternion about Z
        pose.pose.orientation.z = math.sin(theta / 2.0)
        pose.pose.orientation.w = math.cos(theta / 2.0)
        goal.pose = pose

        latest_nav_status = "active"
        self._broadcast_nav_status()
        self.get_logger().info(f"Sending nav goal ({x:.2f}, {y:.2f}, {theta:.2f} rad)")

        future = self.nav_action_client.send_goal_async(goal)
        future.add_done_callback(self._on_goal_response)

    def _on_goal_response(self, future):
        global latest_nav_status
        goal_handle = future.result()
        if not goal_handle or not goal_handle.accepted:
            latest_nav_status = "failed"
            self._broadcast_nav_status()
            self.get_logger().warn("Nav goal rejected by server")
            return
        self._nav_goal_handle = goal_handle
        goal_handle.get_result_async().add_done_callback(self._on_goal_result)

    def _on_goal_result(self, future):
        global latest_nav_status, latest_nav_goal
        # action_msgs/GoalStatus: 4 = SUCCEEDED, 5 = CANCELED, 6 = ABORTED
        status = future.result().status
        if status == 4:
            latest_nav_status = "succeeded"
        elif status == 5:
            latest_nav_status = "canceled"
        else:
            latest_nav_status = "failed"
        self.get_logger().info(f"Nav goal finished: {latest_nav_status}")
        self._nav_goal_handle = None
        self._broadcast_nav_status()

    def _handle_nav_cancel_sync(self):
        global latest_nav_status, latest_nav_goal
        if not self.use_mock and self._nav_goal_handle is not None:
            self._nav_goal_handle.cancel_goal_async()
        latest_nav_status = "canceled"
        latest_nav_goal = None
        self._broadcast_nav_status()
        self.get_logger().info("Nav goal canceled")

    # --- Localization status (từ relocalization_node) ---
    def loc_status_callback(self, msg: String):
        # Định dạng "state:score" (vd "tracking:0.123"). Parse an toàn.
        global latest_telemetry
        try:
            state, _, score = msg.data.partition(":")
            with telemetry_lock:
                latest_telemetry["localization"] = {
                    "state": state or "unknown",
                    "score": float(score) if score else 0.0,
                }
        except Exception:
            pass

    # --- Lưu map (slam_toolbox) ---
    def _broadcast_save_result(self, ok: bool, detail: str):
        self.broadcast_message_async({"type": "save_map_result", "ok": ok, "detail": detail})

    def _handle_save_map_sync(self, name: str):
        # Chuẩn hóa tên an toàn → ~/maps/<name> (.pgm/.yaml + .posegraph)
        safe = "".join(c for c in name if c.isalnum() or c in ("_", "-")) or "map"
        maps_dir = os.path.join(os.path.expanduser("~"), "maps")
        os.makedirs(maps_dir, exist_ok=True)
        full = os.path.join(maps_dir, safe)

        if self.use_mock or not ROS_AVAILABLE:
            self.get_logger().info(f"[mock] save_map -> {full}")
            self._broadcast_save_result(True, full)
            return

        if not SLAM_SRV_AVAILABLE:
            self.get_logger().error("slam_toolbox srv không khả dụng — không thể lưu map.")
            self._broadcast_save_result(False, "slam_toolbox services unavailable")
            return

        try:
            # 1. SaveMap: xuất .pgm + .yaml (dùng với map_server/AMCL)
            if self.save_map_client.wait_for_service(timeout_sec=2.0):
                req = SlamSaveMap.Request()
                req.name.data = full
                self.save_map_client.call_async(req)
            else:
                self._broadcast_save_result(False, "/slam_toolbox/save_map không sẵn sàng")
                return
            # 2. SerializePoseGraph: xuất .posegraph để resume mapping sau này
            if self.serialize_client.wait_for_service(timeout_sec=2.0):
                req2 = SerializePoseGraph.Request()
                req2.filename = full
                self.serialize_client.call_async(req2)
            self.get_logger().info(f"Đã yêu cầu lưu map -> {full}")
            self._broadcast_save_result(True, full)
        except Exception as e:
            self.get_logger().error(f"Lưu map thất bại: {e}")
            self._broadcast_save_result(False, str(e))

    # --- Đặt pose ban đầu cho AMCL (2D Pose Estimate) ---
    def _handle_set_initial_pose_sync(self, x: float, y: float, theta: float):
        if self.use_mock or not ROS_AVAILABLE:
            self.get_logger().info(f"[mock] init_pose ({x:.2f}, {y:.2f}, {theta:.2f})")
            return
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = "map"
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.pose.position.x = x
        msg.pose.pose.position.y = y
        msg.pose.pose.orientation.z = math.sin(theta / 2.0)
        msg.pose.pose.orientation.w = math.cos(theta / 2.0)
        # Covariance khởi tạo hợp lý: ~0.5m vị trí, ~0.26rad góc
        msg.pose.covariance[0] = 0.25
        msg.pose.covariance[7] = 0.25
        msg.pose.covariance[35] = 0.0685
        self.initialpose_pub.publish(msg)
        self.get_logger().info(f"Published /initialpose ({x:.2f}, {y:.2f}, {theta:.2f})")

    # --- Client Command Handlers ---
    def _handle_web_teleop_sync(self, linear: float, angular: float):
        self.target_linear = linear
        self.target_angular = angular
        
        # Publish ROS message directly if not in mock mode
        if not self.use_mock:
            twist = Twist()
            twist.linear.x = float(linear)
            twist.angular.z = float(angular)
            self.cmd_vel_pub.publish(twist)
        else:
            with telemetry_lock:
                latest_telemetry["velocity"]["linear"] = linear
                latest_telemetry["velocity"]["angular"] = angular

    def _handle_web_clean_sync(self, action: str):
        self.is_cleaning = (action == "start")
        self.get_logger().info(f"Manual override clean mode: {action}")
        
        # Publish trigger message
        clean_msg = Bool()
        clean_msg.data = self.is_cleaning
        self.auto_clean_pub.publish(clean_msg)
        
        with telemetry_lock:
            latest_telemetry["is_cleaning"] = self.is_cleaning

    def broadcast_message_async(self, payload: Dict[str, Any]):
        # Called from the ROS2 (rclpy.spin) thread. Hand the coroutine to the
        # uvicorn loop captured at startup — get_event_loop() here would return
        # this thread's (non-running) loop and silently drop the message.
        if server_loop is not None and server_loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self.ws_broadcast(payload),
                server_loop
            )

    async def ws_broadcast(self, payload: Dict[str, Any]):
        for ws in list(websocket_clients):
            try:
                await ws.send_json(payload)
            except Exception:
                if ws in websocket_clients:
                    websocket_clients.remove(ws)

    # --- Mock Simulation Logic ---
    def init_mock_map(self):
        global latest_map
        width = 60
        height = 60
        res = 0.1
        
        # Populate simulated occupancy grid map
        # -1 = unknown, 0 = free, 100 = wall
        grid = [0] * (width * height)
        
        # Draw mock outer boundaries
        for x in range(width):
            grid[x] = 100
            grid[x + (height - 1) * width] = 100
        for y in range(height):
            grid[y * width] = 100
            grid[(width - 1) + y * width] = 100
            
        # Draw some mock rooms / walls
        for y in range(15, 45):
            grid[25 + y * width] = 100
        for x in range(10, 25):
            grid[x + 20 * width] = 100
        for x in range(35, 50):
            grid[x + 35 * width] = 100

        # Inject some unknown blocks
        for y in range(5):
            for x in range(5):
                grid[(x + 5) + (y + 5) * width] = -1
                grid[(x + 45) + (y + 45) * width] = -1

        latest_map["map_data"] = grid
        latest_map["map_info"] = {
            "resolution": res,
            "width": width,
            "height": height,
            "origin_x": -3.0,
            "origin_y": -3.0,
            "origin_theta": 0.0
        }

    def mock_update_loop(self):
        global latest_telemetry, latest_camera_frame
        
        # 1. Update pose using integration of target velocities
        with telemetry_lock:
            dt = 0.05
            v = latest_telemetry["velocity"]["linear"]
            w = latest_telemetry["velocity"]["angular"]
            theta = latest_telemetry["robot_pose"]["theta"]
            
            # Simple unicycle dynamics
            theta += w * dt
            # Normalize theta to -PI to PI
            theta = (theta + math.pi) % (2 * math.pi) - math.pi
            
            dx = v * math.cos(theta) * dt
            dy = v * math.sin(theta) * dt
            
            x = latest_telemetry["robot_pose"]["x"] + dx
            y = latest_telemetry["robot_pose"]["y"] + dy
            
            # Mock bounds collision checking (-2.5 to 2.5 meters)
            x = max(-2.5, min(2.5, x))
            y = max(-2.5, min(2.5, y))
            
            latest_telemetry["robot_pose"]["x"] = x
            latest_telemetry["robot_pose"]["y"] = y
            latest_telemetry["robot_pose"]["theta"] = theta
            
            # Simulate TF Tree diagnostics for mockup visualization
            latest_telemetry["tf_tree"] = {
                "map_to_odom": "Active (xyz: 0.00, 0.00, 0.00)",
                "odom_to_base_footprint": f"Active (xyz: {x:.2f}, {y:.2f}, 0.00)",
                "base_footprint_to_base_link": "Active (xyz: 0.00, 0.00, 0.04)",
                "base_link_to_laser_frame": "Active (xyz: 0.00, 0.00, 0.08)",
                "base_link_to_imu_link": "Active (xyz: 0.00, 0.00, 0.02)"
            }
            
            # 2. Generate simulated LiDAR scans
            points = []
            lidar_stop = False
            for angle_deg in range(0, 360, 10):
                angle_rad = angle_deg * (math.pi / 180.0)
                # Calculate simulated distances depending on robot direction
                # Add some simulated walls
                dist = 2.8 - (x * math.cos(angle_rad) + y * math.sin(angle_rad))
                
                # Perturb ranges to simulate sensor noise
                dist += 0.02 * math.sin(time.time() * 2.0 + angle_deg)
                dist = max(0.1, min(4.0, dist))
                
                # Check emergency stop bounds (<30cm in frontal 180deg)
                if abs(angle_rad) < math.pi / 2 and dist < 0.3:
                    lidar_stop = True
                    
                points.append({
                    "x": dist * math.cos(angle_rad),
                    "y": dist * math.sin(angle_rad)
                })
                
            latest_telemetry["lidar_scan"] = points
            latest_telemetry["lidar_emergency"] = lidar_stop
            
            # 3. Simulate random YOLO detections and emergency state
            t = time.time()
            detections = []
            yolo_stop = False
            
            # A mock cable appears at time intervals
            if int(t / 8) % 2 == 0:
                # Mock high-risk cable detection
                detections.append({"class": "cable", "confidence": 0.88, "bbox": [80, 100, 30, 20]})
                yolo_stop = True
            
            # A mock shoe appears at other intervals
            if int(t / 12) % 2 == 0:
                detections.append({"class": "shoe", "confidence": 0.92, "bbox": [200, 150, 80, 50]})
                yolo_stop = True
                
            # Muted detections (toys, cups, safe blocks)
            if int(t / 5) % 2 == 0:
                detections.append({"class": "chair", "confidence": 0.74, "bbox": [10, 10, 40, 60]})
                
            latest_telemetry["yolo_detections"] = detections
            latest_telemetry["yolo_emergency"] = yolo_stop

            # 4. Draw dynamic simulated camera image using OpenCV
            img = np.zeros((240, 320, 3), dtype=np.uint8)
            
            # Draw blue grid background
            for grid_x in range(0, 320, 40):
                cv2.line(img, (grid_x, 0), (grid_x, 240), (20, 20, 0), 1)
            for grid_y in range(0, 240, 40):
                cv2.line(img, (0, grid_y), (320, grid_y), (20, 20, 0), 1)
                
            # Draw a beautiful rotating target coordinate system
            cx, cy = 160, 120
            rot = int(t * 15) % 360
            cv2.circle(img, (cx, cy), 50, (0, 40, 0), 2)
            cv2.line(img, 
                     (int(cx + 60 * math.cos(rot * math.pi/180)), int(cy + 60 * math.sin(rot * math.pi/180))),
                     (int(cx - 60 * math.cos(rot * math.pi/180)), int(cy - 60 * math.sin(rot * math.pi/180))),
                     (0, 80, 0), 1)
            
            # Draw YOLO boundary boxes on image
            for det in detections:
                box = det["bbox"]
                cls = det["class"]
                color = (0, 0, 255) if cls in ["cable", "shoe"] else (0, 255, 255)
                cv2.rectangle(img, (box[0], box[1]), (box[0] + box[2], box[1] + box[3]), color, 2)
                cv2.putText(img, f"{cls} {int(det['confidence']*100)}%", (box[0], box[1] - 5),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1)

            # Draw UI status text overlays
            cv2.putText(img, "YOLOv11n Simulation", (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
            cv2.putText(img, f"POS: X={x:.2f} Y={y:.2f}", (10, 215), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
            cv2.putText(img, f"FPS: 10.0", (250, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 120, 0), 1)
            
            # Encode frame to JPEG bytes
            _, jpeg = cv2.imencode('.jpg', img)
            latest_camera_frame = jpeg.tobytes()


def main(args=None):
    if ROS_AVAILABLE:
        rclpy.init(args=args)
        # Default to use_mock_ros:=False when launching in production
        node = WebNode()
        try:
            rclpy.spin(node)
        except KeyboardInterrupt:
            pass
        finally:
            node.destroy_node()
            rclpy.shutdown()
    else:
        print("[INFO] ROS2 is not available. Running WebNode standalone in mock mode.")
        node = WebNode()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("Shutting down standalone server...")

if __name__ == '__main__':
    main()
