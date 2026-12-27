#!/bin/bash
# 干净环境下的 Nav2 导航验证：彻底清场 -> 启动仿真 -> 启动 Nav2 -> 设定初始位姿 -> 发目标 -> 检查到达
source /opt/ros/humble/setup.bash
source /root/nav2_ws/install/setup.bash

echo "=== 阶段 0：彻底清理残留进程 ==="
bash /root/verify/cleanup_all.sh

echo "=== 阶段 1：启动 headless 仿真 ==="
ros2 launch /root/verify/verify_sim_only.launch.py > /root/nav_sim.log 2>&1 &
SIM_PID=$!
sleep 20

echo "=== 仿真关键节点 ==="
timeout 10 ros2 node list 2>&1 | head -20

echo "=== 阶段 2：启动 Nav2 导航栈 ==="
ros2 launch nav2_demo navigation.launch.py map:=/root/nav2_map.yaml > /root/nav_stack.log 2>&1 &
NAV_PID=$!
sleep 25

echo "=== 阶段 3：发布初始位姿 (0,0,0) ==="
timeout 10 ros2 topic pub --once /initialpose geometry_msgs/msg/PoseWithCovarianceStamped \
  "{header: {frame_id: 'map'}, pose: {pose: {position: {x: 0.0, y: 0.0, z: 0.0}, orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}}}}" 2>&1 | head -5
sleep 5

echo "=== 阶段 4：发送导航目标 (x=1.0, y=0.0) ==="
timeout 90 ros2 action send_goal /navigate_to_pose nav2_msgs/action/NavigateToPose \
  "{pose: {header: {frame_id: 'map'}, pose: {position: {x: 1.0, y: 0.0, z: 0.0}, orientation: {x: 0.0, y: 0.0, z: 0.0, w: 1.0}}}}" \
  --feedback > /root/nav_goal.log 2>&1
echo "GOAL_DONE"
echo "--- 目标结果(尾部) ---"
tail -25 /root/nav_goal.log

echo "=== 阶段 5：检查 odom 是否移动 ==="
timeout 8 ros2 topic echo /odom --once 2>&1 | head -12

echo "=== 阶段 6：导航栈错误 ==="
grep -iE 'error|failed|exception' /root/nav_stack.log | head -25

echo "=== 阶段 7：清理 ==="
kill $NAV_PID $SIM_PID 2>/dev/null
bash /root/verify/cleanup_all.sh
echo "DONE_V2"
