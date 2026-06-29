import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')

    # Paths to other launches
    state_pub_launch = os.path.join(pkg_share, 'launch', 'robot_state_publisher.launch.py')
    odom_imu_launch = os.path.join(pkg_share, 'launch', 'odom_imu.launch.py')

    # Path to slam params
    slam_config_path = os.path.join(pkg_share, 'config', 'mapper_params_online_async.yaml')

    # Auto-detect active LiDAR serial port
    serial_port_path = '/dev/ttyUSB0'
    if not os.path.exists('/dev/ttyUSB0') and os.path.exists('/dev/ttyUSB1'):
        serial_port_path = '/dev/ttyUSB1'

    return LaunchDescription([
        # Launch robot_state_publisher
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(state_pub_launch)
        ),
        # Launch odom, imu and EKF
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(odom_imu_launch)
        ),
        # Launch RPLIDAR A1 driver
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
            }]
        ),
        # Launch Safety Node
        Node(
            package='livar_bot',
            executable='safety_node',
            name='safety_node',
            output='screen'
        ),
        # Launch slam_toolbox using official launch file with auto-lifecycle management
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(get_package_share_directory('slam_toolbox'), 'launch', 'online_async_launch.py')
            ),
            launch_arguments={
                'slam_params_file': slam_config_path,
                'use_sim_time': 'false'
            }.items()
        )
    ])
