import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    """MỨC 1 — Cầm tay: đưa LiDAR đi quanh phòng để dựng map.

    Không cần motor/xe. Vì không có odometry bánh xe, ta publish một TF tĩnh
    odom -> base_footprint (identity) và để slam_toolbox tự scan-matching sinh
    ra map -> odom bám theo chuyển động thật của tay cầm. Đi bộ chậm, trong
    phòng có đặc trưng (tránh hành lang trắng dài).
    """
    pkg_share = get_package_share_directory('livar_bot')

    # --- Launch arguments ---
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

    # Paths
    state_pub_launch = os.path.join(pkg_share, 'launch', 'robot_state_publisher.launch.py')
    slam_config_path = os.path.join(pkg_share, 'config', 'mapper_params_online_async.yaml')

    # Auto-detect active LiDAR serial port
    serial_port_path = '/dev/rplidar'
    if not os.path.exists('/dev/rplidar'):
        serial_port_path = '/dev/ttyUSB0'
        if not os.path.exists('/dev/ttyUSB0') and os.path.exists('/dev/ttyUSB1'):
            serial_port_path = '/dev/ttyUSB1'

    # 1. Robot description / static TF tree (base_footprint -> base_link -> laser_frame ...)
    robot_state_publisher = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(state_pub_launch)
    )

    # 2. Static odom -> base_footprint (identity). Handheld has no wheel odometry;
    #    slam_toolbox provides map -> odom via scan matching.
    static_odom_tf = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='static_odom_to_footprint',
        arguments=['0', '0', '0', '0', '0', '0', 'odom', 'base_footprint']
    )

    # 3. RPLIDAR A1 driver -> /scan (frame_id: laser_frame)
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

    # 4. slam_toolbox (online async) -> /map + map->odom TF
    slam_toolbox = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('slam_toolbox'), 'launch', 'online_async_launch.py')
        ),
        launch_arguments={
            'slam_params_file': slam_config_path,
            'use_sim_time': 'false'
        }.items()
    )

    # 5. Web dashboard (FastAPI + WebSocket): stream /map + robot pose real-time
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
        robot_state_publisher,
        static_odom_tf,
        sllidar_node,
        slam_toolbox,
        web_node,
    ])
