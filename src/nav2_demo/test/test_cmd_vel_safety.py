"""cmd_vel_safety 安全护栏单元测试。

同时兼容 pytest 与 python3 -m unittest discover，无需额外 mock 框架。
纯函数用例不依赖 ROS2 运行时；节点级用例仅初始化 rclpy，用 Recorder
替换发布者，避免依赖 DDS 传输与真实时钟调度。
"""

import math
import time
import unittest

from geometry_msgs.msg import Twist

from nav2_demo.cmd_vel_safety import (
    clamp,
    compute_safe_cmd,
    is_finite_twist,
    rate_limit,
)

MAX_LIN = 0.4
MAX_ANG = 1.0
ACC_LIN = 2.0
ACC_ANG = 4.0
DT = 0.1


def make_twist(x=0.0, y=0.0, z=0.0):
    msg = Twist()
    msg.linear.x = x
    msg.linear.y = y
    msg.angular.z = z
    return msg


class TestPureSafetyFunctions(unittest.TestCase):
    def test_clamp_symmetric(self):
        self.assertAlmostEqual(clamp(0.9, 0.4), 0.4)
        self.assertAlmostEqual(clamp(-0.9, 0.4), -0.4)
        self.assertAlmostEqual(clamp(0.2, 0.4), 0.2)

    def test_is_finite_twist_accepts_normal(self):
        self.assertTrue(is_finite_twist(make_twist(0.3, 0.0, -0.5)))

    def test_is_finite_twist_rejects_nan_in_any_field(self):
        msg = make_twist(0.3)
        msg.linear.z = float('nan')
        self.assertFalse(is_finite_twist(msg))
        msg = make_twist(float('nan'))
        self.assertFalse(is_finite_twist(msg))
        msg = make_twist(z=float('nan'))
        self.assertFalse(is_finite_twist(msg))

    def test_is_finite_twist_rejects_inf(self):
        self.assertFalse(is_finite_twist(make_twist(float('inf'))))
        self.assertFalse(is_finite_twist(make_twist(z=float('-inf'))))

    def test_rate_limit_both_directions(self):
        self.assertAlmostEqual(rate_limit(0.0, 0.5, 0.2), 0.2)
        self.assertAlmostEqual(rate_limit(0.0, -0.5, 0.2), -0.2)
        self.assertAlmostEqual(rate_limit(0.1, 0.2, 0.2), 0.2)

    def test_nan_command_produces_zero_speed(self):
        safe, flags = compute_safe_cmd(
            make_twist(float('nan')), DT,
            MAX_LIN, MAX_ANG, ACC_LIN, ACC_ANG,
            prev_linear_x=0.3, prev_angular_z=0.5,
        )
        self.assertTrue(flags['invalid'])
        self.assertEqual(
            (safe.linear.x, safe.linear.y, safe.angular.z), (0.0, 0.0, 0.0))

    def test_inf_command_produces_zero_speed(self):
        safe, flags = compute_safe_cmd(
            make_twist(z=float('inf')), DT,
            MAX_LIN, MAX_ANG, ACC_LIN, ACC_ANG,
        )
        self.assertTrue(flags['invalid'])
        self.assertEqual(safe.angular.z, 0.0)

    def test_clamp_only(self):
        safe, flags = compute_safe_cmd(
            make_twist(x=0.8, z=-2.0), DT,
            MAX_LIN, MAX_ANG, ACC_LIN, ACC_ANG,
            prev_linear_x=0.4, prev_angular_z=-1.0,
        )
        self.assertTrue(flags['clamped'])
        self.assertFalse(flags['rate_limited'])
        self.assertAlmostEqual(safe.linear.x, 0.4)
        self.assertAlmostEqual(safe.angular.z, -1.0)

    def test_rate_limit_only(self):
        safe, flags = compute_safe_cmd(
            make_twist(x=0.3, z=0.5), DT,
            MAX_LIN, MAX_ANG, ACC_LIN, ACC_ANG,
        )
        self.assertFalse(flags['clamped'])
        self.assertTrue(flags['rate_limited'])
        self.assertAlmostEqual(safe.linear.x, 0.2)   # 2.0 * 0.1
        self.assertAlmostEqual(safe.angular.z, 0.4)  # 4.0 * 0.1

    def test_clamp_and_rate_limit_combined(self):
        safe, flags = compute_safe_cmd(
            make_twist(x=2.0), DT,
            MAX_LIN, MAX_ANG, ACC_LIN, ACC_ANG,
        )
        self.assertTrue(flags['clamped'])
        self.assertTrue(flags['rate_limited'])
        self.assertAlmostEqual(safe.linear.x, 0.2)

    def test_normal_command_passes_through(self):
        safe, flags = compute_safe_cmd(
            make_twist(x=0.1, z=-0.2), DT,
            MAX_LIN, MAX_ANG, ACC_LIN, ACC_ANG,
        )
        self.assertFalse(any(flags.values()))
        self.assertAlmostEqual(safe.linear.x, 0.1)
        self.assertAlmostEqual(safe.angular.z, -0.2)

    def test_non_positive_dt_uses_minimum_step(self):
        safe, _ = compute_safe_cmd(
            make_twist(x=0.4), 0.0,
            MAX_LIN, MAX_ANG, ACC_LIN, ACC_ANG,
        )
        self.assertAlmostEqual(safe.linear.x, 0.02)  # 2.0 * 0.01
        self.assertTrue(math.isfinite(safe.linear.x))


class _Recorder:
    def __init__(self):
        self.messages = []

    def publish(self, msg):
        self.messages.append(msg)


class TestSafetyNodeRuntime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import rclpy
        cls.rclpy = rclpy
        rclpy.init()

    @classmethod
    def tearDownClass(cls):
        cls.rclpy.shutdown()

    def setUp(self):
        from nav2_demo.cmd_vel_safety import CmdVelSafety
        self.node = CmdVelSafety()
        self.node.watchdog_timeout = 0.06
        self.node.publisher = _Recorder()
        self.node.diag_pub = _Recorder()

    def tearDown(self):
        self.node.destroy_node()

    def test_watchdog_stops_and_recovers(self):
        self.node.on_cmd(make_twist(x=0.2))
        self.assertEqual(len(self.node.publisher.messages), 1)
        self.assertFalse(self.node.watchdog_active)

        time.sleep(0.09)
        self.node.check_watchdog()
        self.assertTrue(self.node.watchdog_active)
        self.assertAlmostEqual(self.node.publisher.messages[-1].linear.x, 0.0)

        self.node.on_cmd(make_twist(x=0.2))
        self.assertFalse(self.node.watchdog_active)

    def test_invalid_command_does_not_refresh_watchdog(self):
        self.node.on_cmd(make_twist(x=0.2))
        time.sleep(0.09)
        self.node.on_cmd(make_twist(x=float('nan')))
        self.assertEqual(self.node.invalid_count, 1)
        self.assertFalse(self.node.watchdog_active)

        self.node.check_watchdog()
        self.assertTrue(self.node.watchdog_active)
        self.assertEqual(self.node.publisher.messages[-1].linear.x, 0.0)

    def test_diagnostics_reports_error_on_invalid(self):
        from diagnostic_msgs.msg import DiagnosticStatus
        self.node.on_cmd(make_twist(x=float('inf')))
        self.node.publish_diagnostics()
        status = self.node.diag_pub.messages[0].status[0]
        self.assertEqual(status.level, DiagnosticStatus.ERROR)
        self.assertEqual(status.name, 'cmd_vel_safety')
        keys = {kv.key for kv in status.values}
        self.assertIn('invalid_count', keys)
        self.assertIn('watchdog_active', keys)


if __name__ == '__main__':
    unittest.main()
