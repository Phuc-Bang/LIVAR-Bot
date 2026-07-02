import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')

    # Declare launch arguments
    port_arg = DeclareLaunchArgument(
        'port',
        default_value='8000',
        description='Port for the web dashboard FastAPI server'
    )

    use_mock_ros_arg = DeclareLaunchArgument(
        'use_mock_ros',
        default_value='false',
        description='Flag to use mock ROS2 simulation data in web_node'
    )

    use_ekf_arg = DeclareLaunchArgument(
        'use_ekf',
        default_value='false',
        description='Set to true if using physical wheels/IMU. Set to false if holding LiDAR by hand.'
    )

    # Path to configurations
    slam_config_path = os.path.join(pkg_share, 'config', 'mapper_params_online_async.yaml')
    ekf_config_path = os.path.join(pkg_share, 'config', 'ekf.yaml')

    # Auto-detect active LiDAR serial port
    serial_port_path = '/dev/ttyUSB0'
    if not os.path.exists('/dev/ttyUSB0') and os.path.exists('/dev/ttyUSB1'):
        serial_port_path = '/dev/ttyUSB1'

    # --- HARDWARE DRIVERS & ESTIMATORS (Conditional) ---
    
    # 1. Static TF publisher (odom -> base_footprint) when EKF is disabled
    # Uses position-based arguments for 100% compatibility across ROS2 versions
    static_odom_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='static_odom_to_footprint',
        arguments=['0', '0', '0', '0', '0', '0', 'odom', 'base_footprint'],
        condition=UnlessCondition(LaunchConfiguration('use_ekf'))
    )

    # 2. Physical IMU Node (only when EKF is enabled)
    imu_node = Node(
        package='livar_bot',
        executable='imu_node',
        name='imu_node',
        output='screen',
        parameters=[{'use_mock_i2c': False}],
        condition=IfCondition(LaunchConfiguration('use_ekf'))
    )

    # 3. Motor Odometry Node (only when EKF is enabled)
    motor_odom_node = Node(
        package='livar_bot',
        executable='motor_odom_node',
        name='motor_odom_node',
        output='screen',
        condition=IfCondition(LaunchConfiguration('use_ekf'))
    )

    # 4. EKF Estimator Node (only when EKF is enabled)
    ekf_node = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_config_path],
        condition=IfCondition(LaunchConfiguration('use_ekf'))
    )

    # --- CORE RUNNING NODES (Always Enabled) ---

    # 5. Robot State Publisher (Static robot URDF frames)
    robot_state_publisher = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_share, 'launch', 'robot_state_publisher.launch.py')
        )
    )

    # 6. RPLIDAR A1 Driver Node
    sllidar_node = Node(
        package='sllidar_ros2',
        executable='sllidar_node',
        name='sllidar_node',
        output='screen',
        parameters=[{
            'channel_type': 'serial',
            'serial_port': serial_port_path,
            'serial_baudrate': 115200,
            'frame_id': 'laser_frame',
            'inverted': False,
            'angle_compensate': True,
        }]
    )

    # 7. Safety Node (Failsafe monitoring)
    # Disabled when fusion_decision_node is active (use_ekf=true) to avoid
    # both nodes publishing conflicting Twist to /cmd_vel.
    # fusion_decision_node subsumes safety_node: it has its own LiDAR check
    # plus YOLO-based semantic obstacle avoidance.
    safety_node = Node(
        package='livar_bot',
        executable='safety_node',
        name='safety_node',
        output='screen',
        condition=UnlessCondition(LaunchConfiguration('use_ekf'))
    )

    # 8. SLAM Toolbox Node (Auto mapping & localization)
    # Declared directly as a Node to prevent duplicate lifecycle transition bugs in ROS2 Jazzy
    slam_toolbox = Node(
        package='slam_toolbox',
        executable='async_slam_toolbox_node',
        name='slam_toolbox',
        output='screen',
        parameters=[slam_config_path, {'use_sim_time': False}]
    )

    # 9. Camera driver node (OpenCV CSI) - Disabled in handheld mode to save 30% CPU
    usb_cam_node = Node(
        package='livar_bot',
        executable='camera_node',
        name='camera_node',
        output='screen',
        parameters=[{
            'image_width': 320,
            'image_height': 240,
            'fps': 10.0
        }],
        condition=IfCondition(LaunchConfiguration('use_ekf'))
    )

    # 10. YOLO AI Node - Disabled in handheld mode to save 50% CPU
    yolo_node = Node(
        package='livar_bot',
        executable='yolo_node',
        name='yolo_node',
        output='screen',
        parameters=[{
            'use_mock_yolo': False,
            'model_path': 'yolov11n.pt',
            'publish_rate': 5.0
        }],
        condition=IfCondition(LaunchConfiguration('use_ekf'))
    )

    # 11. Fusion Decision Node - Disabled in handheld mode to save CPU
    fusion_decision_node = Node(
        package='livar_bot',
        executable='fusion_decision_node',
        name='fusion_decision_node',
        output='screen',
        parameters=[{
            'safety_distance': 0.30,
            'slowdown_factor': 0.5
        }],
        condition=IfCondition(LaunchConfiguration('use_ekf'))
    )

    # 12. Web Node Node (FastAPI / Websocket Server)
    web_node = Node(
        package='livar_bot',
        executable='web_node',
        name='web_node',
        output='screen',
        parameters=[{
            'port': LaunchConfiguration('port'),
            'use_mock_ros': LaunchConfiguration('use_mock_ros'),
            'web_dist_path': os.path.join(pkg_share, 'web', 'dist')
        }]
    )

    return LaunchDescription([
        port_arg,
        use_mock_ros_arg,
        use_ekf_arg,
        static_odom_tf,
        imu_node,
        motor_odom_node,
        ekf_node,
        robot_state_publisher,
        sllidar_node,
        safety_node,
        slam_toolbox,
        web_node,
        usb_cam_node,
        yolo_node,
        fusion_decision_node
    ])
