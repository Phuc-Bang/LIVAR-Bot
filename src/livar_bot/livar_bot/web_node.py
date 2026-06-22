import os
import sys
import json
import time
import math
import threading
import asyncio
from typing import Set, Dict, Any, List

try:
    import rclpy
    from rclpy.node import Node
    from geometry_msgs.msg import Twist
    from nav_msgs.msg import OccupancyGrid, Odometry
    from sensor_msgs.msg import Image, LaserScan
    from std_msgs.msg import String
    ROS_AVAILABLE = True
except ImportError:
    ROS_AVAILABLE = False
    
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
    class OccupancyGrid: pass
    class Odometry: pass
    class Image: pass
    class LaserScan: pass
    class String: pass

# FastAPI and Uvicorn imports
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse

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
    "is_cleaning": False
}

latest_map: Dict[str, Any] = {
    "map_data": [],
    "map_info": None
}

latest_camera_frame: bytes = b''
websocket_clients: Set[WebSocket] = set()

# Initialize FastAPI App
app = FastAPI(title="LIVAR-Bot API Gateway")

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
    except Exception as e:
        print(f"Error sending initial map to client: {e}")
        
    try:
        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            
            if msg.get("type") == "teleop":
                linear = msg.get("linear", 0.0)
                angular = msg.get("angular", 0.0)
                
                # Retrieve the active WebNode instance to publish command
                node = WebNode.get_instance()
                if node:
                    node.handle_web_teleop(linear, angular)
                    
            elif msg.get("type") == "clean":
                action = msg.get("action", "stop")
                node = WebNode.get_instance()
                if node:
                    node.handle_web_clean(action)
                    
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
        self.declare_parameter('web_dist_path', '')
        self.declare_parameter('port', 8000)
        self.declare_parameter('use_mock_ros', True)
        
        self.port = self.get_parameter('port').value
        self.use_mock = self.get_parameter('use_mock_ros').value
        
        # Target velocity variables
        self.target_linear = 0.0
        self.target_angular = 0.0
        self.is_cleaning = False
        
        # Try to find web_dist_path
        dist_path = self.get_parameter('web_dist_path').value
        if not dist_path:
            try:
                from ament_index_python.packages import get_package_share_directory
                dist_path = os.path.join(get_package_share_directory('livar_bot'), 'web', 'dist')
            except Exception:
                dist_path = ''
                
            if not dist_path or not os.path.exists(dist_path):
                current_dir = os.path.dirname(os.path.abspath(__file__))
                dev_path = os.path.abspath(os.path.join(current_dir, '..', '..', '..', 'web', 'dist'))
                if os.path.exists(dev_path):
                    dist_path = dev_path
                else:
                    dist_path = 'web/dist'
                    
        self.get_logger().info(f"Serving static files from: {dist_path}")
        
        # Setup static files route if path exists
        if os.path.exists(dist_path):
            app.mount("/assets", StaticFiles(directory=os.path.join(dist_path, "assets")), name="assets")
            
            @app.get("/")
            async def serve_index():
                return Response(content=open(os.path.join(dist_path, "index.html")).read(), media_type="text/html")
        else:
            self.get_logger().error(f"Static files directory not found: {dist_path}. Dashboard UI will not be served directly.")
            @app.get("/")
            async def serve_index():
                return {"message": "LIVAR-Bot Backend API Running. React static assets not built or found."}

        # Setup ROS2 publishers & subscribers
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel_raw', 10)
        
        if not self.use_mock:
            self.map_sub = self.create_subscription(OccupancyGrid, '/map', self.map_callback, 10)
            self.odom_sub = self.create_subscription(Odometry, '/odometry/filtered', self.odom_callback, 10)
            self.camera_sub = self.create_subscription(Image, '/camera/image_raw', self.camera_callback, 10)
            self.yolo_sub = self.create_subscription(String, '/yolo_detections', self.yolo_callback, 10)
            self.scan_sub = self.create_subscription(LaserScan, '/scan', self.scan_callback, 10)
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

    def run_uvicorn(self, port: int):
        self.get_logger().info(f"Starting FastAPI Web Server on port {port}...")
        try:
            uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
        except Exception as e:
            self.get_logger().error(f"Failed to start FastAPI server: {e}")

    # --- Real ROS2 Callbacks ---
    def map_callback(self, msg: OccupancyGrid):
        global latest_map
        latest_map["map_data"] = list(msg.data)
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
            latest_telemetry["robot_pose"]["x"] = msg.pose.pose.position.x
            latest_telemetry["robot_pose"]["y"] = msg.pose.pose.position.y
            # Convert quaternion to yaw/theta
            q = msg.pose.pose.orientation
            siny_cosp = 2 * (q.w * q.z + q.x * q.y)
            cosy_cosp = 1 - 2 * (q.y * q.y + q.z * q.z)
            yaw = math.atan2(siny_cosp, cosy_cosp)
            latest_telemetry["robot_pose"]["theta"] = yaw
            
            # Update current velocities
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
                if abs(curr_angle) < math.pi / 2 and r < 0.3:
                    lidar_stop = True
            
        with telemetry_lock:
            latest_telemetry["lidar_scan"] = points
            latest_telemetry["lidar_emergency"] = lidar_stop

    # --- Client Command Handlers ---
    def handle_web_teleop(self, linear: float, angular: float):
        self.target_linear = linear
        self.target_angular = angular
        
        # Publish ROS message directly if not in mock mode
        if not self.use_mock:
            twist = Twist()
            twist.linear.x = linear
            twist.angular.z = angular
            self.cmd_vel_pub.publish(twist)
        else:
            with telemetry_lock:
                latest_telemetry["velocity"]["linear"] = linear
                latest_telemetry["velocity"]["angular"] = angular

    def handle_web_clean(self, action: str):
        self.is_cleaning = (action == "start")
        self.get_logger().info(f"Manual override clean mode: {action}")
        with telemetry_lock:
            latest_telemetry["is_cleaning"] = self.is_cleaning

    def broadcast_message_async(self, payload: Dict[str, Any]):
        # Fast broadcast helper
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.run_coroutine_threadsafe(
                self.ws_broadcast(payload),
                loop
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
