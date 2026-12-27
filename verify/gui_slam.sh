#!/bin/bash
set +u
export DISPLAY=host.docker.internal:0
export LIBGL_ALWAYS_SOFTWARE=1
source /opt/ros/humble/setup.bash
source /root/nav2_ws/install/setup.bash

echo "=== 清理残留 ==="
pkill -9 -f "[g]zserver|[g]zclient|[r]os2 launch|[s]lam_toolbox|[r]viz2|[c]md_vel_safety" 2>/dev/null || true
sleep 2

echo "=== 启动 Gazebo GUI + 小车 ==="
nohup ros2 launch nav2_demo spawn_robot.launch.py > /root/gui_slam_robot.log 2>&1 < /dev/null &
sleep 16

echo "=== 启动 SLAM + RViz2 ==="
nohup ros2 launch nav2_demo slam.launch.py > /root/gui_slam_slam.log 2>&1 < /dev/null &
sleep 16

echo "=== 进程 ==="
ps aux | grep -E "gzserver|gzclient|slam_toolbox|rviz2" | grep -v grep | awk '{print $2, $11, $12}' | head -10

echo "=== X 窗口 ==="
timeout 10 xwininfo -root -tree 2>&1 | grep -iE "gazebo|rviz" | head -10

echo "=== 话题与坐标系 ==="
timeout 15 ros2 topic list 2>/dev/null | grep -E "scan|odom|map|cmd_vel|clock|tf" | sort
echo "--- TF frames ---"
timeout 10 ros2 run tf2_tools view_frames 2>&1 | tail -5

echo "=== SLAM/RViz 日志关键行 ==="
grep -iE "error|warn|failed|frame|map|slam|rviz" /root/gui_slam_slam.log | tail -25
