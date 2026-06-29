"""
Localization trên map đã lưu (AMCL) — định vị khi tái khởi động.

Chuỗi: robot_state_publisher + EKF (odom→base_footprint) + RPLIDAR + map_server + AMCL.
Phải có map đã lưu trước. Lưu map khi đang chạy SLAM:
    ros2 run nav2_map_server map_saver_cli -f ~/maps/livar_map

Chạy:
    ros2 launch livar_bot localization.launch.py map:=$HOME/maps/livar_map.yaml

So với slam.launch.py: thay slam_toolbox (mode mapping) bằng map_server + AMCL
(mode localization). EKF + sensors giữ nguyên để có nguồn odom cho AMCL.
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')

    state_pub_launch = os.path.join(pkg_share, 'launch', 'robot_state_publisher.launch.py')
    odom_imu_launch = os.path.join(pkg_share, 'launch', 'odom_imu.launch.py')
    amcl_params = os.path.join(pkg_share, 'config', 'amcl_localization.yaml')
    default_map = os.path.join(os.path.expanduser('~'), 'maps', 'livar_map.yaml')

    map_arg = DeclareLaunchArgument(
        'map', default_value=default_map,
        description='Đường dẫn tới file map .yaml đã lưu (map_saver_cli)')
    # use_ekf=false (mặc định): LiDAR cầm tay → static odom->base_footprint.
    # AMCL cần odometry để track khi di chuyển; static odom chỉ đủ cho global/initial
    # localization khi đứng yên. Bật use_ekf=true khi đã có motor/encoder + IMU thật.
    use_ekf_arg = DeclareLaunchArgument(
        'use_ekf', default_value='false',
        description='true = IMU+motor_odom+EKF; false = static odom->base_footprint')
    use_sim_time = LaunchConfiguration('use_sim_time', default='false')
    map_file = LaunchConfiguration('map')
    use_ekf = LaunchConfiguration('use_ekf')

    # Auto-detect LiDAR serial port (giống slam.launch.py)
    serial_port_path = '/dev/ttyUSB0'
    if not os.path.exists('/dev/ttyUSB0') and os.path.exists('/dev/ttyUSB1'):
        serial_port_path = '/dev/ttyUSB1'

    return LaunchDescription([
        map_arg,
        use_ekf_arg,
        DeclareLaunchArgument('use_sim_time', default_value='false'),

        # TF tree từ URDF
        IncludeLaunchDescription(PythonLaunchDescriptionSource(state_pub_launch)),

        # Nguồn odom -> base_footprint:
        #  - use_ekf=false: static TF (LiDAR cầm tay, không odom bánh xe)
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='static_odom_to_footprint',
            arguments=['0', '0', '0', '0', '0', '0', 'odom', 'base_footprint'],
            condition=UnlessCondition(use_ekf),
        ),
        #  - use_ekf=true: IMU + motor_odom + EKF (cần phần cứng thật)
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(odom_imu_launch),
            condition=IfCondition(use_ekf),
        ),

        # RPLIDAR A1 -> /scan
        Node(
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
            }],
        ),

        # Hàng rào an toàn LiDAR
        Node(
            package='livar_bot',
            executable='safety_node',
            name='safety_node',
            output='screen',
        ),

        # map_server: nạp map đã lưu (yaml_filename ghi đè từ launch arg)
        Node(
            package='nav2_map_server',
            executable='map_server',
            name='map_server',
            output='screen',
            parameters=[amcl_params, {
                'use_sim_time': use_sim_time,
                'yaml_filename': map_file,
            }],
        ),

        # AMCL: định vị map -> odom
        Node(
            package='nav2_amcl',
            executable='amcl',
            name='amcl',
            output='screen',
            parameters=[amcl_params, {'use_sim_time': use_sim_time}],
        ),

        # Giám sát covariance, xoay phục hồi khi lạc
        Node(
            package='livar_bot',
            executable='relocalization_node',
            name='relocalization_node',
            output='screen',
        ),

        # Lifecycle manager: tự configure + activate map_server & amcl
        Node(
            package='nav2_lifecycle_manager',
            executable='lifecycle_manager',
            name='lifecycle_manager_localization',
            output='screen',
            parameters=[{
                'use_sim_time': use_sim_time,
                'autostart': True,
                'node_names': ['map_server', 'amcl'],
            }],
        ),
    ])
