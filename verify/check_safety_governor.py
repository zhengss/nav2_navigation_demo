#!/usr/bin/env python3
"""安全护栏在线行为验收：限幅、斜率、NaN 防护与看门狗停车。

需在已启动 cmd_vel_safety 的 ROS2 环境中运行（例如 verify_sim_only.launch.py）。
通过则打印 [PASS] 并退出 0，否则打印 [FAIL] 并退出 1。
"""

import math
import sys
import time

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import Twist
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy


class SafetyGovernorCheck(Node):
    def __init__(self):
        super().__init__('safety_governor_check')
        qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
            depth=10,
        )
        self.pub = self.create_publisher(Twist, '/cmd_vel', 1)
        self.safe_msgs = []
        self.diag_statuses = []
        self.create_subscription(Twist, '/cmd_vel_safe', self.on_safe, qos)
        self.create_subscription(
            DiagnosticArray, '/diagnostics', self.on_diagnostics, qos)

    def on_safe(self, msg):
        self.safe_msgs.append((time.monotonic(), msg))

    def on_diagnostics(self, msg):
        for st in msg.status:
            if st.name == 'cmd_vel_safety':
                self.diag_statuses.append(st)

    def spin_for(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            rclpy.spin_once(self, timeout_sec=0.02)

    def publish(self, x=0.0, z=0.0):
        msg = Twist()
        msg.linear.x = x
        msg.angular.z = z
        self.pub.publish(msg)


def main():
    rclpy.init()
    node = SafetyGovernorCheck()
    node.spin_for(1.0)
    results = []

    try:
        # 1) 限幅 + 斜率限制：持续发超限指令
        start_idx = len(node.safe_msgs)
        end = time.monotonic() + 0.8
        while time.monotonic() < end:
            node.publish(2.0, 5.0)
            node.spin_for(0.05)
        window = node.safe_msgs[start_idx:]
        clamped_ok = bool(window) and all(
            abs(m.linear.x) <= 0.4 + 1e-6 and abs(m.angular.z) <= 1.0 + 1e-6
            for _, m in window)
        slew_ok = True
        for (t0, m0), (t1, m1) in zip(window, window[1:]):
            dt = max(t1 - t0, 0.01)
            if abs(m1.linear.x - m0.linear.x) > 2.0 * dt + 0.05:
                slew_ok = False
                break
        results.append(('限幅 <= 0.4 m/s / 1.0 rad/s', clamped_ok))
        results.append(('斜率限制 <= 2.0 m/s^2', slew_ok))

        # 2) NaN 防护：输出零速
        start_idx = len(node.safe_msgs)
        node.publish(float('nan'), 0.0)
        node.spin_for(0.3)
        nan_window = node.safe_msgs[start_idx:]
        nan_ok = bool(nan_window) and all(
            m.linear.x == 0.0 and m.angular.z == 0.0 for _, m in nan_window)
        results.append(('NaN 指令输出零速', nan_ok))

        # 3) 看门狗：停发 0.9s 后自动停车并上报诊断
        node.publish(0.2, 0.0)
        node.spin_for(0.1)
        start_idx = len(node.safe_msgs)
        diag_start = len(node.diag_statuses)
        node.spin_for(0.9)
        wd_window = node.safe_msgs[start_idx:]
        wd_ok = bool(wd_window) and any(
            m.linear.x == 0.0 and m.angular.z == 0.0 for _, m in wd_window)
        diag_ok = any(
            any(kv.key == 'watchdog_active' and kv.value == 'True'
                for kv in st.values)
            for st in node.diag_statuses[diag_start:])
        results.append(('看门狗超时自动停车', wd_ok))
        results.append(('/diagnostics 上报 watchdog_active', diag_ok))
    finally:
        node.destroy_node()
        rclpy.shutdown()

    for name, ok in results:
        print(f'[{"PASS" if ok else "FAIL"}] {name}')
    return 0 if all(ok for _, ok in results) else 1


if __name__ == '__main__':
    sys.exit(main())
