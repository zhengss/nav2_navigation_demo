#!/bin/bash
# 容器内执行：编译项目 + 静态检查
set -o pipefail
source /opt/ros/humble/setup.bash

echo "========== 1. ROS 版本 =========="
printenv ROS_DISTRO

echo "========== 2. 检查关键依赖包 =========="
for pkg in slam_toolbox nav2_bringup nav2_bt_navigator gazebo_ros gazebo_ros_pkgs ros2_control; do
  if ros2 pkg prefix "$pkg" >/dev/null 2>&1; then
    echo "[OK]   $pkg -> $(ros2 pkg prefix "$pkg")"
  else
    echo "[MISS] $pkg 未安装"
  fi
done

echo "========== 3. Python 语法检查 =========="
python3 -m py_compile /root/nav2_ws/src/nav2_demo/nav2_demo/cmd_vel_safety.py && echo "[OK] cmd_vel_safety.py 语法通过"
for f in /root/nav2_ws/src/nav2_demo/launch/*.launch.py; do
  python3 -m py_compile "$f" && echo "[OK] $(basename "$f") 语法通过"
done

echo "========== 4. xacro 展开 URDF =========="
xacro /root/nav2_ws/src/nav2_demo/urdf/diff_robot.urdf.xacro > /root/diff_robot.urdf 2>/root/xacro.err
if [ $? -eq 0 ] && [ -s /root/diff_robot.urdf ]; then
  echo "[OK] xacro 展开成功，$(wc -l < /root/diff_robot.urdf) 行"
else
  echo "[FAIL] xacro 展开失败："
  cat /root/xacro.err
fi

echo "========== 5. colcon build =========="
cd /root/nav2_ws
colcon build --symlink-install --event-handlers console_direct+ 2>&1 | tee /root/build.log
echo "BUILD_EXIT=${PIPESTATUS[0]}"
