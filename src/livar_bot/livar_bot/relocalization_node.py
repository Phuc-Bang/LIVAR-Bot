"""
relocalization_node — phát hiện "lạc" và tự phục hồi định vị (AMCL).

Giám sát hiệp phương sai (covariance) của /amcl_pose. Khi độ bất định vượt ngưỡng
(robot bị bắt cóc/kidnapped, hoặc scan-match kém), node:
  1. hủy goal navigate_to_pose đang chạy (nếu có) — nhường /cmd_vel_raw, tránh
     velocity_smoother của Nav2 và lệnh xoay phục hồi ghi chồng lệnh lên nhau,
  2. gọi service /reinitialize_global_localization (AMCL phun lại hạt toàn cục),
  3. xoay tại chỗ qua /cmd_vel_raw để gom thêm quét cho tới khi hội tụ,
  4. publish trạng thái lên /localization_status (cho dashboard).

Không tự gửi lại goal khi hồi phục xong (STATE_TRACKING) — người dùng/dashboard
phải tự click lại điểm đến.

Có hysteresis (ngưỡng lost > ngưỡng ok) để tránh dao động trạng thái.
Tuân theo mock pattern của dự án để chạy test trên Windows không có ROS2.
"""
import math
from typing import List, Optional

try:
    import rclpy
    from rclpy.node import Node
    from geometry_msgs.msg import Twist
    from geometry_msgs.msg import PoseWithCovarianceStamped
    from std_msgs.msg import String
    from std_srvs.srv import Empty
    from action_msgs.srv import CancelGoal
    ROS_AVAILABLE = True
except ImportError:
    ROS_AVAILABLE = False

    class Node:  # minimal fallback for standalone/test import
        def __init__(self, *args, **kwargs):
            pass

    class Twist: pass
    class PoseWithCovarianceStamped: pass
    class String: pass
    class Empty: pass
    class CancelGoal: pass


# Chỉ số trong covariance 6x6 (row-major) của PoseWithCovariance: x, y, yaw.
_COV_X = 0
_COV_Y = 7
_COV_YAW = 35

# Trạng thái định vị
STATE_TRACKING = "tracking"
STATE_LOST = "lost"
STATE_RECOVERING = "recovering"
STATE_FAILED = "failed"


def localization_uncertainty(covariance: List[float]) -> float:
    """Quy hiệp phương sai pose thành một điểm bất định (lớn = kém tin cậy).

    Lấy độ lệch chuẩn vị trí (x, y) cộng độ lệch chuẩn góc (yaw) có trọng số.
    Trả về math.inf nếu dữ liệu covariance không hợp lệ (an toàn: coi như lạc).
    """
    try:
        pos_std = math.sqrt(max(covariance[_COV_X], 0.0) + max(covariance[_COV_Y], 0.0))
        yaw_std = math.sqrt(max(covariance[_COV_YAW], 0.0))
    except (IndexError, TypeError, ValueError):
        return math.inf
    # Trọng số 0.5 m/rad: 1 rad bất định ~ 0.5 m bất định vị trí.
    return pos_std + 0.5 * yaw_std


def classify_state(score: float, prev_state: str,
                   lost_threshold: float, ok_threshold: float) -> str:
    """Phân loại có hysteresis. lost_threshold phải > ok_threshold.

    - score >= lost_threshold  -> "lost"
    - score <= ok_threshold     -> "tracking"
    - vùng giữa                 -> giữ nguyên trạng thái trước (chống dao động)
    """
    if score >= lost_threshold:
        return STATE_LOST
    if score <= ok_threshold:
        return STATE_TRACKING
    return prev_state


class RelocalizationNode(Node):
    def __init__(self):
        if not ROS_AVAILABLE:
            return
        super().__init__('relocalization_node')

        self.declare_parameter('lost_threshold', 0.6)        # điểm bất định coi là lạc
        self.declare_parameter('ok_threshold', 0.25)         # điểm coi là đã hội tụ
        self.declare_parameter('recovery_angular_speed', 0.5)  # rad/s xoay phục hồi
        self.declare_parameter('recovery_timeout', 30.0)     # giây trước khi báo FAILED
        self.declare_parameter('enable_recovery_motion', True)

        self.lost_threshold = self.get_parameter('lost_threshold').value
        self.ok_threshold = self.get_parameter('ok_threshold').value
        self.recovery_angular_speed = self.get_parameter('recovery_angular_speed').value
        self.recovery_timeout = self.get_parameter('recovery_timeout').value
        self.enable_recovery_motion = self.get_parameter('enable_recovery_motion').value

        self.state = STATE_TRACKING
        self.recovery_started: Optional[float] = None

        self.pose_sub = self.create_subscription(
            PoseWithCovarianceStamped, '/amcl_pose', self.pose_callback, 10)
        self.cmd_pub = self.create_publisher(Twist, '/cmd_vel_raw', 10)
        self.status_pub = self.create_publisher(String, '/localization_status', 10)
        self.reinit_client = self.create_client(Empty, '/reinitialize_global_localization')
        # Hủy goal Nav2 đang chạy khi vào RECOVERING, tránh velocity_smoother và
        # lệnh xoay phục hồi cùng ghi /cmd_vel_raw không kiểm soát. Gọi thẳng service
        # cancel_goal của action server (goal_id rỗng = hủy tất cả goal đang active),
        # không cần ActionClient vì node này không phải bên gửi goal.
        self.nav_cancel_client = self.create_client(
            CancelGoal, '/navigate_to_pose/_action/cancel_goal')

        self.get_logger().info("RelocalizationNode initialized.")

    def pose_callback(self, msg: PoseWithCovarianceStamped):
        score = localization_uncertainty(list(msg.pose.covariance))
        prev = self.state

        if self.state in (STATE_TRACKING, STATE_LOST):
            self.state = classify_state(score, self.state,
                                        self.lost_threshold, self.ok_threshold)
            if self.state == STATE_LOST and prev != STATE_LOST:
                self._begin_recovery(score)
        elif self.state == STATE_RECOVERING:
            self._continue_recovery(score)

        if self.state != prev:
            self.get_logger().info(
                f"Localization {prev} -> {self.state} (score={score:.3f})")
        self._publish_status(score)

    def _begin_recovery(self, score: float):
        self.get_logger().warn(f"Localization lost (score={score:.3f}); relocalizing.")
        self.state = STATE_RECOVERING
        self.recovery_started = self._now()
        self._cancel_nav_goal()
        # EAFP: thử gọi service phun lại hạt; bỏ qua nếu chưa sẵn sàng.
        try:
            if self.reinit_client.service_is_ready():
                self.reinit_client.call_async(Empty.Request())
        except Exception as e:  # noqa: BLE001 - chỉ log, không để node chết
            self.get_logger().warn(f"reinitialize service call failed: {e}")

    def _cancel_nav_goal(self):
        # Nav2 dừng publish /cmd_vel_raw khi goal bị hủy — nhường hẳn topic
        # cho lệnh xoay phục hồi bên dưới, tránh 2 nguồn ghi chồng lệnh.
        # goal_info mặc định (goal_id toàn zero) = hủy MỌI goal đang active.
        try:
            if self.nav_cancel_client.service_is_ready():
                self.nav_cancel_client.call_async(CancelGoal.Request())
        except Exception as e:  # noqa: BLE001 - chỉ log, không để node chết
            self.get_logger().warn(f"cancel navigate_to_pose goal failed: {e}")

    def _continue_recovery(self, score: float):
        if score <= self.ok_threshold:
            self._stop_motion()
            self.state = STATE_TRACKING
            self.recovery_started = None
            self.get_logger().info("Relocalized successfully.")
            return

        if self.recovery_started is not None and \
                (self._now() - self.recovery_started) > self.recovery_timeout:
            self._stop_motion()
            self.state = STATE_FAILED
            self.get_logger().error("Relocalization timed out; needs manual pose estimate.")
            return

        if self.enable_recovery_motion:
            twist = Twist()
            twist.angular.z = self.recovery_angular_speed
            self.cmd_pub.publish(twist)

    def _stop_motion(self):
        self.cmd_pub.publish(Twist())

    def _publish_status(self, score: float):
        msg = String()
        msg.data = f"{self.state}:{score:.3f}"
        self.status_pub.publish(msg)

    def _now(self) -> float:
        return self.get_clock().now().nanoseconds / 1e9


def main(args=None):
    if not ROS_AVAILABLE:
        print("ROS2 not detected. Cannot run relocalization_node.")
        return
    rclpy.init(args=args)
    node = RelocalizationNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
