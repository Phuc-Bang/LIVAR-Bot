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
    
    # 1. Dynamic static TF broadcaster (odom -> base_footprint) when EKF is disabled
    # This ensures exact real-time timestamps and prevents SLAM synchronization issues
    static_odom_tf = Node(
        package='livar_bot',
        executable='static_odom_broadcaster',
        name='static_odom_broadcaster',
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
    safety_node = Node(
        package='livar_bot',
        executable='safety_node',
        name='safety_node',
        output='screen'
    )

    # 8. SLAM Toolbox Node (Auto mapping & localization)
    slam_toolbox = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('slam_toolbox'), 'launch', 'online_async_launch.py')
        ),
        launch_arguments={
            'slam_params_file': slam_config_path,
            'use_sim_time': 'false'
        }.items()
    )

    # 9. Web Node Node (FastAPI / Websocket Server)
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

    # 10. Camera Node
    camera_node = Node(
        package='livar_bot',
        executable='camera_node',
        name='camera_node',
        output='screen',
        parameters=[{
            'image_width': 320,
            'image_height': 240,
            'fps': 10.0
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
        camera_node
    ])
