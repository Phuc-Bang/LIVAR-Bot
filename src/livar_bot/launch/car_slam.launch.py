"""MỨC 2a/2b — Trên xe: SLAM khi robot tự di chuyển.

Khác với handheld_slam.launch.py: nguồn odometry đến từ ESP32 (micro-ROS base
controller) thay vì TF tĩnh. ESP32 subscribe /cmd_vel → điều khiển L298N, đọc
MPU-6050 → publish /imu/data + /odom (thô). Pi chạy micro_ros_agent để nhận các
topic đó, rồi EKF (robot_localization) fuse /odom + /imu/data → /odometry/filtered
+ TF odom→base_footprint cho slam_toolbox.

Bật autonomous exploration (m-explore-ros2) bằng: explore:=true (cần Nav2 chạy —
xem navigation/ nav2.launch.py). Mặc định explore:=false để lái tay (teleop) quét.

Chạy:
    ros2 launch livar_bot car_slam.launch.py
    #    - micro-ROS agent nối ESP32 qua USB serial: đổi esp32_dev nếu cổng khác
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument, OpaqueFunction
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def reset_esp32_serial(context, *args, **kwargs):
    esp32_dev_val = LaunchConfiguration('esp32_dev').perform(context)
    if os.path.exists(esp32_dev_val):
        import time
        try:
            import serial
            ser = serial.Serial(esp32_dev_val, 115200, timeout=1)
            ser.dtr = False
            ser.rts = True
            time.sleep(0.1)
            ser.dtr = True
            ser.rts = False
            time.sleep(0.1)
            ser.dtr = False
            ser.rts = False
            ser.close()
            print(f"[Launch] Successfully hardware-reset ESP32 on {esp32_dev_val}")
            time.sleep(0.5)
        except Exception as e:
            print(f"[Launch] Failed to reset ESP32 on {esp32_dev_val}: {e}")


def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')

    state_pub_launch = os.path.join(pkg_share, 'launch', 'robot_state_publisher.launch.py')
    slam_config_path = os.path.join(pkg_share, 'config', 'mapper_params_online_async.yaml')
    ekf_config_path = os.path.join(pkg_share, 'config', 'ekf.yaml')

    # --- Launch arguments ---
    port_arg = DeclareLaunchArgument('port', default_value='8000')
    use_mock_ros_arg = DeclareLaunchArgument('use_mock_ros', default_value='false')
    esp32_dev_arg = DeclareLaunchArgument(
        'esp32_dev', default_value='/dev/ttyUSB_esp32',
        description='Cổng USB serial của ESP32 (micro-ROS transport)')
    explore_arg = DeclareLaunchArgument(
        'explore', default_value='false',
        description='true = tự khám phá bằng m-explore (cần Nav2 chạy)')

    esp32_dev = LaunchConfiguration('esp32_dev')

    # Auto-detect LiDAR serial port (ESP32 dùng cổng riêng esp32_dev)
    serial_port_path = '/dev/rplidar'
    if not os.path.exists('/dev/rplidar'):
        serial_port_path = '/dev/ttyUSB0'
        if not os.path.exists('/dev/ttyUSB0') and os.path.exists('/dev/ttyUSB1'):
            serial_port_path = '/dev/ttyUSB1'

    # 1. TF tree từ URDF
    robot_state_publisher = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(state_pub_launch)
    )

    # 2. micro-ROS Agent: cầu nối ESP32 (base controller) ↔ ROS2 graph trên Pi.
    #    ESP32 publish /odom + /imu/data, subscribe /cmd_vel.
    micro_ros_agent = Node(
        package='micro_ros_agent',
        executable='micro_ros_agent',
        name='micro_ros_agent',
        output='screen',
        arguments=['serial', '--dev', esp32_dev],
    )

    # 3. EKF: fuse /odom (ESP32, covariance cao) + /imu/data → /odometry/filtered
    #    + TF odom→base_footprint.
    ekf_node = Node(
        package='robot_localization',
        executable='ekf_node',
        name='ekf_filter_node',
        output='screen',
        parameters=[ekf_config_path],
    )

    # 4. RPLIDAR A1 → /scan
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
            'scan_mode': 'Standard',
        }],
    )

    # 5. Hàng rào an toàn LiDAR: chèn giữa lệnh điều hướng và ESP32.
    #    Nav2/teleop → /cmd_vel_raw → safety_node → /cmd_vel → ESP32.
    safety_node = Node(
        package='livar_bot',
        executable='safety_node',
        name='safety_node',
        output='screen',
    )

    # 6. slam_toolbox (online async) → /map + map→odom
    slam_toolbox = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('slam_toolbox'), 'launch', 'online_async_launch.py')
        ),
        launch_arguments={
            'slam_params_file': slam_config_path,
            'use_sim_time': 'false'
        }.items()
    )

    # 7. Web dashboard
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

    # 8. (Tùy chọn) Custom Autonomous frontier exploration node từ livar_bot package
    explorer_node = Node(
        package='livar_bot',
        executable='explorer_node',
        name='explorer_node',
        output='screen',
        condition=IfCondition(LaunchConfiguration('explore')),
    )

    return LaunchDescription([
        port_arg,
        use_mock_ros_arg,
        esp32_dev_arg,
        explore_arg,
        OpaqueFunction(function=reset_esp32_serial),
        robot_state_publisher,
        micro_ros_agent,
        ekf_node,
        sllidar_node,
        safety_node,
        slam_toolbox,
        web_node,
        explorer_node,
    ])
