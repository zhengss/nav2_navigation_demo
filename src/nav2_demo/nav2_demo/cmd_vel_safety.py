"""
cmd_vel 安全护栏节点 (Safety Governor).

作用：夹在 Nav2 与底盘之间，对速度指令做多层保护：
  1. 数值合法性：拒绝 NaN / Inf，非法帧直接输出零速停车；
  2. 限幅：线速度 / 角速度不允许超过阈值；
  3. 斜率限制：限制加速度，防止规划器突变指令让机器人打滑或倾覆；
  4. 看门狗：超过 watchdog_timeout 未收到有效指令，自动发布零速度停车。

订阅 /cmd_vel        (Nav2 输出，QoS depth=1，避免积压旧指令)
发布 /cmd_vel_safe   (底盘 / Gazebo 差速插件订阅)
发布 /diagnostics    (诊断状态，便于观测限幅、非法帧与看门狗)

核心计算逻辑抽成纯函数，便于不依赖 ROS2 运行时做单元测试。
"""

import math

import rclpy
from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue
from geometry_msgs.msg import Twist
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy


def clamp(value, limit):
    """把数值限制在 [-limit, limit]."""
    return max(-limit, min(limit, value))


def is_finite_twist(msg):
    """检查 Twist 的所有字段是否为有限数，防止 NaN/Inf 传播到底盘."""
    return all(math.isfinite(v) for v in (
        msg.linear.x, msg.linear.y, msg.linear.z,
        msg.angular.x, msg.angular.y, msg.angular.z,
    ))


def rate_limit(previous, target, max_delta):
    """把目标值相对上一拍的变化限制在 max_delta 内."""
    delta = target - previous
    if abs(delta) <= max_delta:
        return target
    return previous + math.copysign(max_delta, delta)


def compute_safe_cmd(msg, dt, max_linear, max_angular,
                     max_linear_accel, max_angular_accel,
                     prev_linear_x=0.0, prev_linear_y=0.0,
                     prev_angular_z=0.0):
    """
    计算安全速度指令，返回 (Twist, flags).

    flags 包含 invalid / clamped / rate_limited 三个布尔标记，便于诊断与测试。
    """
    safe = Twist()
    flags = {'invalid': False, 'clamped': False, 'rate_limited': False}

    if not is_finite_twist(msg):
        flags['invalid'] = True
        return safe, flags

    # 1) 限幅
    raw_x = clamp(msg.linear.x, max_linear)
    raw_y = clamp(msg.linear.y, max_linear)
    raw_z = clamp(msg.angular.z, max_angular)
    flags['clamped'] = (
        abs(raw_x - msg.linear.x) > 1e-9
        or abs(raw_y - msg.linear.y) > 1e-9
        or abs(raw_z - msg.angular.z) > 1e-9
    )

    # 2) 斜率限制（dt <= 0 时按最小控制周期处理，避免除零或负时间）
    step = max(dt, 0.01)
    dlin = max_linear_accel * step
    dang = max_angular_accel * step
    safe.linear.x = rate_limit(prev_linear_x, raw_x, dlin)
    safe.linear.y = rate_limit(prev_linear_y, raw_y, dlin)
    safe.angular.z = rate_limit(prev_angular_z, raw_z, dang)

    flags['rate_limited'] = (
        abs(safe.linear.x - raw_x) > 1e-9
        or abs(safe.linear.y - raw_y) > 1e-9
        or abs(safe.angular.z - raw_z) > 1e-9
    )
    return safe, flags


class CmdVelSafety(Node):
    def __init__(self):
        super().__init__('cmd_vel_safety')

        self.declare_parameter('max_linear', 0.4)            # m/s
        self.declare_parameter('max_angular', 1.0)           # rad/s
        self.declare_parameter('watchdog_timeout', 0.5)      # s
        self.declare_parameter('max_linear_accel', 2.0)      # m/s^2
        self.declare_parameter('max_angular_accel', 4.0)     # rad/s^2
        self.declare_parameter('diagnostics_period', 0.1)    # s

        self._load_params()
        self.add_on_set_parameters_callback(self._on_parameters)

        # depth=1：只关心最新一条速度指令，避免旧消息积压干扰看门狗
        cmd_qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.VOLATILE,
            depth=1,
        )
        self.publisher = self.create_publisher(Twist, '/cmd_vel_safe', cmd_qos)
        self.subscription = self.create_subscription(
            Twist, '/cmd_vel', self.on_cmd, cmd_qos)
        self.diag_pub = self.create_publisher(
            DiagnosticArray, '/diagnostics', 10)

        self.last_cmd_time = self.get_clock().now()
        self.last_cmd_stamp = None
        self.prev_safe = Twist()
        self.has_cmd = False
        self.watchdog_active = False
        self.invalid_count = 0
        self.clamp_count = 0
        self.rate_limit_count = 0

        self.create_timer(0.05, self.check_watchdog)
        self._diag_timer = self.create_timer(
            self.diagnostics_period, self.publish_diagnostics)
        self.get_logger().info(
            f'cmd_vel_safety 已启动: max_linear={self.max_linear}, '
            f'max_angular={self.max_angular}, '
            f'max_linear_accel={self.max_linear_accel}, '
            f'max_angular_accel={self.max_angular_accel}, '
            f'timeout={self.watchdog_timeout}s')

    def _load_params(self):
        self.max_linear = self.get_parameter('max_linear').value
        self.max_angular = self.get_parameter('max_angular').value
        self.watchdog_timeout = self.get_parameter('watchdog_timeout').value
        self.max_linear_accel = self.get_parameter('max_linear_accel').value
        self.max_angular_accel = self.get_parameter('max_angular_accel').value
        self.diagnostics_period = self.get_parameter('diagnostics_period').value

    def _on_parameters(self, params):
        from rcl_interfaces.msg import SetParametersResult

        positive = {'max_linear', 'max_angular', 'watchdog_timeout',
                    'max_linear_accel', 'max_angular_accel', 'diagnostics_period'}
        for param in params:
            if param.name in positive:
                val = param.value
                if (isinstance(val, bool) or not isinstance(val, (int, float))
                        or not math.isfinite(val) or val <= 0):
                    return SetParametersResult(
                        successful=False,
                        reason=f'{param.name} 必须为有限正数')

        old_period = self.diagnostics_period
        self._load_params()
        if self.diagnostics_period != old_period:
            self.destroy_timer(self._diag_timer)
            self._diag_timer = self.create_timer(
                self.diagnostics_period, self.publish_diagnostics)
        return SetParametersResult(successful=True)

    def _age_seconds(self):
        if self.last_cmd_stamp is None:
            return float('inf')
        return (self.get_clock().now() - self.last_cmd_stamp).nanoseconds / 1e9

    def on_cmd(self, msg):
        now = self.get_clock().now()
        dt = ((now - self.last_cmd_stamp).nanoseconds / 1e9
              if self.last_cmd_stamp is not None else 0.05)

        safe, flags = compute_safe_cmd(
            msg, dt,
            self.max_linear, self.max_angular,
            self.max_linear_accel, self.max_angular_accel,
            self.prev_safe.linear.x, self.prev_safe.linear.y,
            self.prev_safe.angular.z,
        )

        if flags['invalid']:
            self.invalid_count += 1
            self.get_logger().error('收到非法速度指令(NaN/Inf)，已输出零速停车')
        else:
            # 只有有效指令才刷新看门狗时间戳
            self.last_cmd_time = now
            self.last_cmd_stamp = now
            self.has_cmd = True
            self.watchdog_active = False

        if flags['clamped']:
            self.clamp_count += 1
        if flags['rate_limited']:
            self.rate_limit_count += 1

        self.prev_safe = safe
        self.publisher.publish(safe)

    def check_watchdog(self):
        if not self.has_cmd or self.watchdog_active:
            return
        if self._age_seconds() > self.watchdog_timeout:
            self.publisher.publish(Twist())  # 全部字段为 0 → 停车
            self.prev_safe = Twist()        # 恢复时从零速开始斜坡
            self.watchdog_active = True
            self.get_logger().warn('看门狗超时：未收到新指令，已自动停车')

    def publish_diagnostics(self):
        status = DiagnosticStatus()
        status.name = 'cmd_vel_safety'
        status.hardware_id = 'cmd_vel_safety'
        age = self._age_seconds()

        if self.watchdog_active or self.invalid_count > 0:
            status.level = DiagnosticStatus.ERROR
            message = '看门狗已停车或收到非法指令'
        elif self.clamp_count > 0 or self.rate_limit_count > 0:
            status.level = DiagnosticStatus.WARN
            message = '已触发限幅或斜率限制'
        else:
            status.level = DiagnosticStatus.OK
            message = '正常'

        status.message = message
        status.values = [
            KeyValue(key='watchdog_active', value=str(self.watchdog_active)),
            KeyValue(key='last_cmd_age_s', value=f'{age:.3f}'),
            KeyValue(key='invalid_count', value=str(self.invalid_count)),
            KeyValue(key='clamp_count', value=str(self.clamp_count)),
            KeyValue(key='rate_limit_count', value=str(self.rate_limit_count)),
        ]

        msg = DiagnosticArray()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.status.append(status)
        self.diag_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = CmdVelSafety()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
