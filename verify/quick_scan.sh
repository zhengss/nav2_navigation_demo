#!/bin/bash
source /opt/ros/humble/setup.bash
source /root/nav2_ws/install/setup.bash
pkill -f gzserver 2>/dev/null
ros2 launch /root/verify/verify_headless.launch.py > /root/quick_scan.log 2>&1 &
PID=$!
sleep 22
echo "=== /scan 单条数据 ==="
timeout 6 ros2 topic echo /scan --once 2>&1 | head -18
echo "=== 节点列表 ==="
timeout 8 ros2 node list 2>&1 | head -20
echo "=== 日志关键错误 ==="
grep -iE 'error|failed|exception|plugin' /root/quick_scan.log | head -20
kill $PID 2>/dev/null
pkill -f gzserver 2>/dev/null
echo "DONE"
