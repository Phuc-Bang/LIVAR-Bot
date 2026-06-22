import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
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

    # 1. Include robot_state_publisher for TF static trees
    robot_state_publisher = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_share, 'launch', 'robot_state_publisher.launch.py')
        )
    )

    # 2. Include EKF base (IMU + Motor + EKF)
    odom_imu = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_share, 'launch', 'odom_imu.launch.py')
        )
    )

    # 3. usb_cam driver node
    usb_cam_node = Node(
        package='usb_cam',
        executable='usb_cam_node_exe',
        name='usb_cam',
        output='screen',
        parameters=[{
            'image_width': 320,
            'image_height': 240,
            'pixel_format': 'yuyv',
            'camera_frame_id': 'camera_link',
        }]
    )

    # 4. YOLO AI Node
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

    # 5. Fusion Decision Node (combines LiDAR & YOLO safety checks)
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

    # 6. Web Dashboard Node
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
        odom_imu,
        usb_cam_node,
        yolo_node,
        fusion_decision_node,
        web_node
    ])
