#!/bin/bash
# Headless 建图验证 v2：单进程持续发速度指令，让小车走遍房间并保存地图
source /opt/ros/humble/setup.bash
source /root/nav2_ws/install/setup.bash

bash /root/verify/cleanup_all.sh >/dev/null 2>&1
echo "=== 启动 headless 仿真(SLAM) ==="
ros2 launch /root/verify/verify_headless.launch.py > /root/slam_launch.log 2>&1 &
LAUNCH_PID=$!
sleep 22

echo "=== 关键话题确认 ==="
timeout 6 ros2 topic echo /scan --once 2>&1 | head -5

echo "=== 持续驱动小车(单进程 25 秒，分段转向) ==="
python3 - <<'PYEOF' > /root/drive.log 2>&1
import rclpy, time
from rclpy.node import Node
from geometry_msgs.msg import Twist
rclpy.init()
n = Node('drive_bot')
pub = n.create_publisher(Twist, '/cmd_vel', 10)
t0 = time.time()
# 分段：直行 -> 左转 -> 直行 -> 右转 -> 直行
segments = [(0.18, 0.0, 5), (0.12, 0.35, 3), (0.18, 0.0, 5), (0.12, -0.35, 3), (0.18, 0.0, 5)]
for lin, ang, dur in segments:
    end = time.time() + dur
    while time.time() < end and (time.time() - t0) < 30:
        msg = Twist()
        msg.linear.x = lin
        msg.angular.z = ang
        pub.publish(msg)
        rclpy.spin_once(n, timeout_sec=0.05)
        time.sleep(0.03)
pub.publish(Twist())
n.destroy_node()
rclpy.shutdown()
PYEOF
echo "驱动完成"

echo "=== 里程计位置(验证是否真的移动) ==="
timeout 6 ros2 topic echo /odom --once 2>&1 | grep -A4 'position:' | head -6

echo "=== /map 消息检查 ==="
timeout 6 ros2 topic echo /map --once 2>&1 | head -12

echo "=== 保存地图 ==="
timeout 20 ros2 run nav2_map_server map_saver_cli -f /root/nav2_map 2>&1 | tail -12
echo "MAP_SAVE_EXIT=${PIPESTATUS[0]}"

echo "=== 地图文件 ==="
ls -la /root/nav2_map.* 2>&1

echo "=== 清理 ==="
kill $LAUNCH_PID 2>/dev/null
bash /root/verify/cleanup_all.sh >/dev/null 2>&1
echo "DONE"
