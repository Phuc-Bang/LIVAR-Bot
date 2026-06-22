import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_share = get_package_share_directory('livar_bot')

    # 1. Include robot_state_publisher to get TF static trees
    robot_state_publisher = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_share, 'launch', 'robot_state_publisher.launch.py')
        )
    )

    # 2. Node driver usb_cam for camera stream
    usb_cam_node = Node(
        package='usb_cam',
        executable='usb_cam_node_exe',
        name='usb_cam',
        output='screen',
        parameters=[{
            'image_width': 640,
            'image_height': 480,
            'pixel_format': 'yuyv',
            'camera_frame_id': 'camera_link',
        }]
    )

    # 3. YOLONode running real AI model (use_mock_yolo:=False) on Pi
    yolo_node = Node(
        package='livar_bot',
        executable='yolo_node',
        name='yolo_node',
        output='screen',
        parameters=[{
            'use_mock_yolo': False,
            'model_path': 'yolov11n.pt',
            'publish_rate': 5.0
        }]
    )

    # 4. FusionDecisionNode combining LiDAR scan + YOLO detections
    fusion_decision_node = Node(
        package='livar_bot',
        executable='fusion_decision_node',
        name='fusion_decision_node',
        output='screen',
        parameters=[{
            'safety_distance': 0.30,
            'slowdown_factor': 0.5
        }]
    )

    return LaunchDescription([
        robot_state_publisher,
        usb_cam_node,
        yolo_node,
        fusion_decision_node
    ])
