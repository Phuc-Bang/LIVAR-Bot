import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')
    
    ekf_config_path = os.path.join(pkg_share, 'config', 'ekf.yaml')

    return LaunchDescription([
        # Launch IMU Node
        Node(
            package='livar_bot',
            executable='imu_node',
            name='imu_node',
            output='screen',
            parameters=[{'use_mock_i2c': False}]
        ),
        # Launch Motor Odom Node
        Node(
            package='livar_bot',
            executable='motor_odom_node',
            name='motor_odom_node',
            output='screen'
        ),
        # Launch robot_localization (EKF Node)
        Node(
            package='robot_localization',
            executable='ekf_node',
            name='ekf_filter_node',
            output='screen',
            parameters=[ekf_config_path]
        )
    ])
