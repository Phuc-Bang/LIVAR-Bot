from setuptools import find_packages, setup
import os
from glob import glob

package_name = 'livar_bot'

setup(
    name=package_name,
    version='0.0.1',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        (os.path.join('share', package_name, 'launch'), glob('launch/*.launch.py')),
        (os.path.join('share', package_name, 'urdf'), glob('urdf/*')),
        (os.path.join('share', package_name, 'config'), glob('config/*')),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='user',
    maintainer_email='user@todo.todo',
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
        ],
    },
)
