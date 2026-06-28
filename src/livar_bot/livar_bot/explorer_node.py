import math

try:
    import rclpy
    from rclpy.node import Node
    from nav_msgs.msg import OccupancyGrid
    from std_msgs.msg import Bool
    from geometry_msgs.msg import PoseStamped
    from nav2_msgs.action import NavigateToPose
    from rclpy.action import ActionClient
    import tf2_ros
    has_ros = True
except ImportError:
    has_ros = False
    class Node:
        def __init__(self, *args, **kwargs):
            pass

def find_frontiers(grid_map):
    data = grid_map.data
    width = grid_map.info.width
    height = grid_map.info.height
    frontiers = []
    
    for y in range(1, height - 1):
        for x in range(1, width - 1):
            idx = y * width + x
            if data[idx] == 0:  # Free space
                # Check 8-neighbors for unknown cells (-1)
                has_unknown = False
                for dy in [-1, 0, 1]:
                    for dx in [-1, 0, 1]:
                        if dx == 0 and dy == 0:
                            continue
                        n_idx = (y + dy) * width + (x + dx)
                        if data[n_idx] == -1:
                            has_unknown = True
                            break
                    if has_unknown:
                        break
                if has_unknown:
                    frontiers.append((x, y))
    return frontiers

def cluster_frontiers(frontiers, min_size=5):
    frontier_set = set(frontiers)
    clusters = []
    
    while frontier_set:
        cell = frontier_set.pop()
        cluster = []
        queue = [cell]
        while queue:
            curr = queue.pop(0)
            cluster.append(curr)
            cx, cy = curr
            for dy in [-1, 0, 1]:
                for dx in [-1, 0, 1]:
                    if dx == 0 and dy == 0:
                        continue
                    neighbor = (cx + dx, cy + dy)
                    if neighbor in frontier_set:
                        frontier_set.remove(neighbor)
                        queue.append(neighbor)
        if len(cluster) >= min_size:
            clusters.append(cluster)
    return clusters

def calculate_centroid(cluster):
    sum_x = sum(c[0] for c in cluster)
    sum_y = sum(c[1] for c in cluster)
    n = len(cluster)
    return float(sum_x) / n, float(sum_y) / n

class ExplorerNode(Node):
    def __init__(self):
        if not has_ros:
            return
        super().__init__('explorer_node')
        
        self.declare_parameter('min_cluster_size', 5)
        self.declare_parameter('explore_rate', 3.0)  # seconds
        
        self.min_cluster_size = self.get_parameter('min_cluster_size').value
        self.explore_rate = self.get_parameter('explore_rate').value
        
        self.auto_clean = False
        self.latest_map = None
        self.nav_in_progress = False
        self.nav_goal_handle = None
        
        # TF lookup
        self.tf_buffer = tf2_ros.Buffer()
        self.tf_listener = tf2_ros.TransformListener(self.tf_buffer, self)
        
        # Action Client to Nav2
        self.nav_client = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        
        # Subs
        self.map_sub = self.create_subscription(OccupancyGrid, '/map', self.map_callback, 10)
        self.clean_sub = self.create_subscription(Bool, '/auto_clean', self.clean_callback, 10)
        
        # Exploration Loop Timer
        self.timer = self.create_timer(self.explore_rate, self.exploration_loop)
        self.get_logger().info("ExplorerNode initialized.")

    def map_callback(self, msg):
        self.latest_map = msg

    def clean_callback(self, msg):
        was_clean = self.auto_clean
        self.auto_clean = msg.data
        if was_clean and not self.auto_clean:
            self.get_logger().info("Auto clean disabled. Canceling current navigation goal...")
            self.cancel_current_goal()

    def cancel_current_goal(self):
        if self.nav_goal_handle is not None:
            self.nav_goal_handle.cancel_goal_async()
            self.nav_goal_handle = None
        self.nav_in_progress = False

    def get_robot_pose(self):
        try:
            trans = self.tf_buffer.lookup_transform('map', 'base_link', rclpy.time.Time())
            return trans.transform.translation.x, trans.transform.translation.y
        except Exception as e:
            self.get_logger().warn(f"Could not look up transform map -> base_link: {e}")
            return None

    def exploration_loop(self):
        if not self.auto_clean or self.nav_in_progress or self.latest_map is None:
            return
            
        robot_pose = self.get_robot_pose()
        if robot_pose is None:
            return
            
        rx, ry = robot_pose
        frontiers = find_frontiers(self.latest_map)
        clusters = cluster_frontiers(frontiers, self.min_cluster_size)
        
        if not clusters:
            self.get_logger().info("No more frontiers found. Mapping complete!")
            self.auto_clean = False
            return
            
        # Convert clusters to world coords and sort by proximity
        goals = []
        info = self.latest_map.info
        res = info.resolution
        orig_x = info.origin.position.x
        orig_y = info.origin.position.y
        
        for c in clusters:
            cx, cy = calculate_centroid(c)
            wx = orig_x + cx * res
            wy = orig_y + cy * res
            dist = math.hypot(wx - rx, wy - ry)
            goals.append((wx, wy, dist))
            
        # Sort nearest first
        goals.sort(key=lambda g: g[2])
        target_x, target_y, _ = goals[0]
        
        self.send_nav_goal(target_x, target_y)

    def send_nav_goal(self, x, y):
        if not self.nav_client.wait_for_server(timeout_sec=1.0):
            self.get_logger().warn("NavigateToPose action server not available.")
            return
            
        self.nav_in_progress = True
        goal_msg = NavigateToPose.Goal()
        goal_msg.pose.header.frame_id = 'map'
        goal_msg.pose.header.stamp = self.get_clock().now().to_msg()
        goal_msg.pose.pose.position.x = x
        goal_msg.pose.pose.position.y = y
        goal_msg.pose.pose.orientation.w = 1.0  # neutral facing
        
        self.get_logger().info(f"Navigating to frontier goal: ({x:.2f}, {y:.2f})")
        send_goal_future = self.nav_client.send_goal_async(goal_msg)
        send_goal_future.add_done_callback(self.goal_response_callback)

    def goal_response_callback(self, future):
        goal_handle = future.result()
        if not goal_handle.accepted:
            self.get_logger().warn("Goal rejected by Nav2 server.")
            self.nav_in_progress = False
            return
        self.nav_goal_handle = goal_handle
        get_result_future = goal_handle.get_result_async()
        get_result_future.add_done_callback(self.goal_result_callback)

    def goal_result_callback(self, future):
        self.nav_goal_handle = None
        self.nav_in_progress = False
        status = future.result().status
        # status == 4 represents Action SUCCEEDED
        if status == 4:
            self.get_logger().info("Reached frontier successfully.")
        else:
            self.get_logger().warn(f"Failed to reach frontier. Status code: {status}")

def main(args=None):
    if not has_ros:
        print("ROS2 not detected. Cannot run node.")
        return
    rclpy.init(args=args)
    node = ExplorerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
