#!/bin/bash
# 彻底清理容器内所有 ROS2/Gazebo 残留进程
pkill -9 -f 'gzserver|gazebo|robot_state_publisher|spawn_entity|cmd_vel_safety|lifecycle_manager|map_server|amcl|controller_server|planner_server|behavior_server|smoother_server|waypoint_follower|bt_navigator|ros2 launch|ros2-daemon' 2>/dev/null
sleep 2
echo "=== 清理后剩余相关进程 ==="
ps aux | grep -E 'ros2|gazebo|gzserver|amcl|bt_navigator|controller_server' | grep -v grep | head -20
echo "CLEANED_ALL"
