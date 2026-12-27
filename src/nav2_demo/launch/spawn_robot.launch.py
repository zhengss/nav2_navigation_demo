"""启动 Gazebo 仿真世界 + 生成差速小车。

运行：ros2 launch nav2_demo spawn_robot.launch.py
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import LaunchConfiguration, Command
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('nav2_demo')
    world = os.path.join(pkg_share, 'worlds', 'room.world')
    xacro_file = os.path.join(pkg_share, 'urdf', 'diff_robot.urdf.xacro')

    robot_desc = Command(['xacro ', xacro_file])

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('gazebo_ros'),
                         'launch', 'gazebo.launch.py')),
        launch_arguments={'world': world, 'verbose': 'false'}.items(),
    )

    spawn = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=['-topic', 'robot_description', '-entity', 'diff_robot',
                   '-x', '0.0', '-y', '0.0', '-z', '0.1'],
        output='screen',
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[{'robot_description': robot_desc, 'use_sim_time': True}],
    )

    # 安全护栏节点：夹在 Nav2 与底盘之间
    safety = Node(
        package='nav2_demo',
        executable='cmd_vel_safety',
        name='cmd_vel_safety',
        output='screen',
        parameters=[{'max_linear': 0.4, 'max_angular': 1.0,
                     'watchdog_timeout': 0.5,
                     'max_linear_accel': 2.0, 'max_angular_accel': 4.0}],
    )

    return LaunchDescription([
        DeclareLaunchArgument('world', default_value=world),
        gazebo,
        robot_state_publisher,
        spawn,
        safety,
    ])
