import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node
import xacro

def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')
    xacro_file = os.path.join(pkg_share, 'urdf', 'livar_bot.urdf.xacro')
    
    # Process xacro to get raw xml
    robot_description_xml = xacro.process_file(xacro_file).toxml()

    return LaunchDescription([
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[{'robot_description': robot_description_xml}]
        )
    ])
