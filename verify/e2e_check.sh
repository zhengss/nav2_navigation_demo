#!/bin/bash
# 一键端到端验收：编译 -> 单元测试 -> 安全护栏在线验证 -> SLAM 建图 -> Nav2 导航
# 在 Docker 容器内执行：bash /root/verify/e2e_check.sh
set -o pipefail
# ROS2 setup.bash references unset AMENT_TRACE_SETUP_FILES, so keep nounset off.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS="${NAV2_WS:-/root/nav2_ws}"
source /opt/ros/humble/setup.bash
source "$WS/install/setup.bash"

FAILED=0
run_step() {
  local name="$1"
  shift
  echo ""
  echo "========== $name =========="
  if "$@"; then
    echo "[PASS] $name"
  else
    echo "[FAIL] $name"
    FAILED=1
  fi
}

check_build() {
  cd "$WS" && colcon build --packages-select nav2_demo --symlink-install
}

check_unit_test() {
  source "$WS/install/setup.bash"
  python3 -m pytest -q "$WS/src/nav2_demo/test"
}

check_safety() {
  bash "$ROOT/cleanup_all.sh" >/dev/null 2>&1
  ros2 launch "$ROOT/verify_sim_only.launch.py" > /root/e2e_sim.log 2>&1 &
  local pid=$!
  sleep 18
  python3 "$ROOT/check_safety_governor.py"
  local rc=$?
  kill "$pid" 2>/dev/null
  bash "$ROOT/cleanup_all.sh" >/dev/null 2>&1
  return "$rc"
}

check_slam() {
  bash "$ROOT/step2_slam_v2.sh" && test -s /root/nav2_map.yaml && test -s /root/nav2_map.pgm
}

check_nav() {
  bash "$ROOT/step3_nav_v2.sh" && grep -q 'SUCCEEDED' /root/nav_goal.log
}

run_step "1/5 colcon build" check_build
run_step "2/5 unit tests (pytest)" check_unit_test
run_step "3/5 safety governor online checks" check_safety
run_step "4/5 SLAM mapping and map save" check_slam
run_step "5/5 Nav2 autonomous navigation" check_nav

echo ""
if [ "$FAILED" -eq 0 ]; then
  echo "========== E2E ALL PASSED =========="
else
  echo "========== E2E FAILED =========="
fi
exit "$FAILED"
