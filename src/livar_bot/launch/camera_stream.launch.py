import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')

    # 1. Custom camera node reading from /dev/video0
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

    # 2. Web node hosting the FastAPI server and WebSocket
    web_node = Node(
        package='livar_bot',
        executable='web_node',
        name='web_node',
        output='screen',
        parameters=[{
            'port': 8000,
            'use_mock_ros': False,
            'web_dist_path': os.path.join(pkg_share, 'web', 'dist')
        }]
    )

    return LaunchDescription([
        camera_node,
        web_node
    ])
