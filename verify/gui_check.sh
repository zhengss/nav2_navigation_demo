#!/bin/bash
# 验证 X11 图形转发是否可用，并启动 Gazebo GUI
set +u
export DISPLAY=${DISPLAY:-host.docker.internal:0}
export LIBGL_ALWAYS_SOFTWARE=1

echo "=== DISPLAY=$DISPLAY ==="
echo "=== X11 工具检测 ==="
which xclock glxinfo 2>/dev/null || true

echo "=== 测试 X Server 连通性与 GLX ==="
timeout 15 glxinfo -B > /root/glxinfo.out 2>&1
if grep -q "OpenGL renderer string" /root/glxinfo.out; then
    echo "X11_CONNECTED=YES"
    head -18 /root/glxinfo.out
else
    echo "X11_CONNECTED=NO"
    head -15 /root/glxinfo.out
    exit 1
fi

echo "=== 启动 Gazebo GUI (spawn_robot.launch.py) ==="
source /opt/ros/humble/setup.bash
source /root/nav2_ws/install/setup.bash
ros2 launch nav2_demo spawn_robot.launch.py > /root/gazebo_gui.log 2>&1 &
LAUNCH_PID=$!
echo "LAUNCH_PID=$LAUNCH_PID"
sleep 25

echo "=== 检查 Gazebo GUI 进程 ==="
pgrep -af "gzclient|gazebo" | head -10 || echo "无 gazebo 进程"
echo "=== 启动日志关键行 ==="
grep -iE "error|warn|failed|gzclient|connected|spawn|laser|diff_drive" /root/gazebo_gui.log | tail -30
echo "=== 话题检查 ==="
timeout 15 ros2 topic list 2>/dev/null | grep -E "scan|odom|cmd_vel|clock|tf" | sort
