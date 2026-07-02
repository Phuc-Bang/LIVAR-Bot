from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'livar_bot'

def get_web_files():
    data_files = []
    setup_dir = os.path.dirname(os.path.abspath(__file__))
    web_dist_dir = os.path.join(setup_dir, 'web', 'dist')
    if not os.path.exists(web_dist_dir):
        return data_files
        
    for root, dirs, files in os.walk(web_dist_dir):
        rel_path = os.path.relpath(root, os.path.join(setup_dir, 'web'))
        install_dir = os.path.join('share', package_name, 'web', rel_path)
        file_list = [os.path.relpath(os.path.join(root, f), setup_dir) for f in files]
        if file_list:
            data_files.append((install_dir, file_list))
    return data_files

data_files = [
    ('share/ament_index/resource_index/packages',
        ['resource/' + package_name]),
    ('share/' + package_name, ['package.xml']),
    (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
    (os.path.join('share', package_name, 'urdf'), glob('urdf/*')),
    (os.path.join('share', package_name, 'config'), glob('config/*')),
]

# Add web static files to installation files list
data_files.extend(get_web_files())

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=data_files,
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='LIVAR-Bot Maintainer',
    maintainer_email='maintainer@livarbot.dev',
    description='LIVAR-Bot Core Package',
    license='Apache-2.0',
    tests_require=['pytest'],
    entry_points={
        'console_scripts': [
            'motor_node = livar_bot.motor_node:main',
            'imu_node = livar_bot.imu_node:main',
            'motor_odom_node = livar_bot.motor_odom_node:main',
            'safety_node = livar_bot.safety_node:main',
            'yolo_node = livar_bot.yolo_node:main',
            'fusion_decision_node = livar_bot.fusion_decision_node:main',
            'web_node = livar_bot.web_node:main',
            'camera_node = livar_bot.camera_node:main',
            'explorer_node = livar_bot.explorer_node:main',
            'static_odom_broadcaster = livar_bot.static_odom_broadcaster:main',
            'relocalization_node = livar_bot.relocalization_node:main',
        ],
    },
)
