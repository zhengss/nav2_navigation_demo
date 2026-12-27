"""Headless 验证用 launch：Gazebo 无界面 server + 小车 + 护栏 + SLAM。
仅用于容器内自动化验证，不替代项目的正式 launch。"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.substitutions import Command
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg = get_package_share_directory('nav2_demo')
    world = os.path.join(pkg, 'worlds', 'room.world')
    xacro_file = os.path.join(pkg, 'urdf', 'diff_robot.urdf.xacro')
    slam_params = os.path.join(pkg, 'config', 'slam_toolbox.yaml')
    robot_desc = Command(['xacro ', xacro_file])

    gzserver = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('gazebo_ros'),
                         'launch', 'gzserver.launch.py')),
        launch_arguments={'world': world, 'verbose': 'false'}.items(),
    )

    spawn = Node(
        package='gazebo_ros', executable='spawn_entity.py',
        arguments=['-topic', 'robot_description', '-entity', 'diff_robot',
                   '-x', '0.0', '-y', '0.0', '-z', '0.1'],
        output='screen',
    )

    rsp = Node(
        package='robot_state_publisher', executable='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_desc, 'use_sim_time': True}],
    )

    safety = Node(
        package='nav2_demo', executable='cmd_vel_safety', name='cmd_vel_safety',
        output='screen',
        parameters=[{'max_linear': 0.4, 'max_angular': 1.0, 'watchdog_timeout': 0.5,
                     'max_linear_accel': 2.0, 'max_angular_accel': 4.0}],
    )

    slam = Node(
        package='slam_toolbox', executable='async_slam_toolbox_node',
        name='slam_toolbox', output='screen',
        parameters=[slam_params, {'use_sim_time': True}],
    )

    return LaunchDescription([gzserver, rsp, spawn, safety, slam])
