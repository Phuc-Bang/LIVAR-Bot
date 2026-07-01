"""MỨC 2c — Điều hướng click-to-goal trên map đã lưu (1 lệnh).

Gộp:
  - localization.launch.py  (robot_state_publisher + odom + RPLIDAR + map_server + AMCL + relocalization)
  - nav2.launch.py          (planner/controller/bt_navigator/behavior/velocity_smoother + lifecycle)
  - web_node                (dashboard: hiển thị map + vị trí robot real-time + click đặt đích)

Sau khi đã quét & lưu map (map_saver_cli), chạy:
    ros2 launch livar_bot navigation.launch.py map:=$HOME/maps/livar_map.yaml use_ekf:=true

Rồi mở dashboard http://<pi>:8000 → bật chế độ đặt đích → click bất kỳ đâu trên map,
robot tự điều hướng tới đó (Nav2). use_ekf:=false nếu vẫn test cầm tay/đứng yên.
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')
    localization_launch = os.path.join(pkg_share, 'launch', 'localization.launch.py')
    nav2_launch = os.path.join(pkg_share, 'launch', 'nav2.launch.py')

    default_map = os.path.join(os.path.expanduser('~'), 'maps', 'livar_map.yaml')

    map_arg = DeclareLaunchArgument('map', default_value=default_map,
                                    description='File map .yaml đã lưu')
    use_ekf_arg = DeclareLaunchArgument('use_ekf', default_value='false',
                                        description='true = EKF (xe thật); false = static odom (cầm tay)')
    use_sim_time_arg = DeclareLaunchArgument('use_sim_time', default_value='false')
    port_arg = DeclareLaunchArgument('port', default_value='8000')
    use_mock_ros_arg = DeclareLaunchArgument('use_mock_ros', default_value='false')

    use_sim_time = LaunchConfiguration('use_sim_time')

    # Localization: map_server + AMCL + sensors + odom
    localization = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(localization_launch),
        launch_arguments={
            'map': LaunchConfiguration('map'),
            'use_ekf': LaunchConfiguration('use_ekf'),
            'use_sim_time': use_sim_time,
        }.items(),
    )

    # Nav2 planner/controller stack (dùng localization ở trên làm nguồn map→odom)
    nav2 = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(nav2_launch),
        launch_arguments={'use_sim_time': use_sim_time}.items(),
    )

    # Dashboard: vị trí robot real-time (từ TF map→base_footprint) + click đặt đích
    web_node = Node(
        package='livar_bot',
        executable='web_node',
        name='web_node',
        output='screen',
        parameters=[{
            'port': LaunchConfiguration('port'),
            'use_mock_ros': LaunchConfiguration('use_mock_ros'),
            'web_dist_path': os.path.join(pkg_share, 'web', 'dist'),
        }],
    )

    return LaunchDescription([
        map_arg,
        use_ekf_arg,
        use_sim_time_arg,
        port_arg,
        use_mock_ros_arg,
        localization,
        nav2,
        web_node,
    ])
