#!/bin/bash
echo "=== ROS 环境 ==="
echo "ROS_DISTRO=$ROS_DISTRO"
echo "=== 关键包（gazebo / nav2 / slam_toolbox / teleop）==="
dpkg -l | grep -E '^ii\s+ros-humble-(gazebo|nav2|slam-toolbox|teleop-twist)' | awk '{printf "%-65s %s\n", $2, $3}'
echo "=== 关键包数量 ==="
dpkg -l | grep -cE '^ii\s+ros-humble-(gazebo|nav2|slam-toolbox|teleop-twist)'
echo "=== ROS Humble 总包数 ==="
dpkg -l | grep -c '^ii\s+ros-humble-'
echo "=== 关键可执行/插件库 ==="
ls /opt/ros/humble/lib/libgazebo_ros_diff_drive.so /opt/ros/humble/lib/libgazebo_ros_ray_sensor.so 2>&1
ls /opt/ros/humble/lib/nav2_bt_navigator/bt_navigator /opt/ros/humble/lib/nav2_controller/controller_server 2>&1
echo "=== apt 源 ==="
grep -rh '^deb ' /etc/apt/sources.list /etc/apt/sources.list.d/ 2>/dev/null | grep -i ros
