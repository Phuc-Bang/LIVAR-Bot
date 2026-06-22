import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
import json

try:
    from cv_bridge import CvBridge
except ImportError:
    CvBridge = None

class YOLONode(Node):
    def __init__(self, use_mock_yolo: bool = True):
        super().__init__('yolo_node')
        
        self.declare_parameter('use_mock_yolo', use_mock_yolo)
        self.declare_parameter('model_path', 'yolov11n.pt')
        self.declare_parameter('publish_rate', 5.0)  # Hz (giới hạn tần suất xử lý để tối ưu Pi 4)

        self.use_mock = self.get_parameter('use_mock_yolo').value
        self.model_path = self.get_parameter('model_path').value
        self.rate = self.get_parameter('publish_rate').value

        # Bridge chuyển đổi ảnh
        if CvBridge is not None:
            self.bridge = CvBridge()
        else:
            self.bridge = None
            self.get_logger().warn("cv_bridge is not installed. Mock Image processing will be used.")

        # Publisher & Subscriber
        self.publisher = self.create_publisher(String, '/yolo_detections', 10)
        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10
        )

        # Cấu hình Model YOLO
        if self.use_mock:
            self.get_logger().info("YOLONode started in MOCK YOLO Mode.")
            self.model = None
        else:
            try:
                from ultralytics import YOLO
                self.model = YOLO(self.model_path)
                self.get_logger().info(f"YOLONode started. YOLO model loaded from: {self.model_path}")
            except Exception as e:
                self.get_logger().error(f"Failed to load YOLO model: {str(e)}. Falling back to MOCK mode.")
                self.use_mock = True
                self.model = None

        # Hạn chế tần suất gọi suy luận (Throttling)
        self.last_inference_time = self.get_clock().now()
        self.min_interval = 1.0 / self.rate

    def image_callback(self, msg: Image) -> None:
        now = self.get_clock().now()
        dt = (now - self.last_inference_time).nanoseconds / 1e9
        
        if dt < self.min_interval:
            return  # Bỏ qua frame nếu chưa đủ thời gian giãn cách
            
        self.last_inference_time = now
        detections = []

        if self.use_mock:
            # Sinh ra dữ liệu mock tĩnh để phục vụ kiểm thử
            # Giả lập phát hiện ra dây điện (cable) và chiếc giày (shoe)
            detections = [
                {"class": "cable", "confidence": 0.88, "bbox": [50, 60, 40, 30]},
                {"class": "shoe", "confidence": 0.75, "bbox": [150, 200, 100, 120]}
            ]
        else:
            if self.bridge is None:
                self.get_logger().error("Cannot run YOLO inference: cv_bridge not available.")
                return
            try:
                # Chuyển đổi định dạng ROS Image -> OpenCV
                cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
                
                # Chạy suy luận (Inference)
                # imgsz=320 để tối ưu tốc độ trên Pi 4
                results = self.model(cv_image, imgsz=320, verbose=False)
                
                for r in results:
                    for box in r.boxes:
                        class_id = int(box.cls[0])
                        class_name = self.model.names[class_id]
                        confidence = float(box.conf[0])
                        xywh = box.xywh[0].tolist()
                        
                        detections.append({
                            "class": class_name,
                            "confidence": confidence,
                            "bbox": [int(x) for x in xywh]
                        })
            except Exception as e:
                self.get_logger().error(f"Error processing image: {str(e)}")
                return

        # Publish kết quả dưới dạng chuỗi JSON
        detection_msg = String()
        detection_msg.data = json.dumps(detections)
        self.publisher.publish(detection_msg)

def main(args=None):
    rclpy.init(args=args)
    # Mặc định dùng model thật khi chạy ngoài môi trường ROS2 trên robot
    node = YOLONode(use_mock_yolo=False)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
