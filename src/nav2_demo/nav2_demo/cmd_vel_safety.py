"""cmd_vel 安全护栏节点 (Safety Governor)

作用：夹在 Nav2 与底盘之间，对速度指令做两层保护：
  1. 限幅：线速度 / 角速度不允许超过阈值（防止规划器异常输出让机器人乱窜）。
  2. 看门狗：超过 watchdog_timeout 没收到新指令，自动发布零速度停车
     （防止上位机崩溃后机器人保持最后一条指令一直冲）。

订阅 /cmd_vel        (Nav2 输出)
发布 /cmd_vel_safe   (底盘 / Gazebo 差速插件订阅)

这个节点刻意做成"单一职责、接口即契约"的形态——这正是后端工程经验
可以迁移到机器人系统的地方：输入输出是固定的消息契约，内部逻辑可替换。
"""

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist


class CmdVelSafety(Node):
    def __init__(self):
        super().__init__('cmd_vel_safety')

        # 参数：可用 ros2 param 或 launch 覆盖，无需改代码
        self.declare_parameter('max_linear', 0.4)       # m/s
        self.declare_parameter('max_angular', 1.0)      # rad/s
        self.declare_parameter('watchdog_timeout', 0.5)  # s
        self.max_linear = self.get_parameter('max_linear').value
        self.max_angular = self.get_parameter('max_angular').value
        self.watchdog_timeout = self.get_parameter('watchdog_timeout').value

        self.publisher = self.create_publisher(Twist, '/cmd_vel_safe', 10)
        self.subscription = self.create_subscription(
            Twist, '/cmd_vel', self.on_cmd, 10)

        self.last_cmd_time = self.get_clock().now()
        self.has_cmd = False
        self.watchdog_active = False

        # 10Hz 检查看门狗
        self.create_timer(0.1, self.check_watchdog)
        self.get_logger().info(
            f'cmd_vel_safety 已启动: max_linear={self.max_linear}, '
            f'max_angular={self.max_angular}, timeout={self.watchdog_timeout}s')

    @staticmethod
    def _clamp(value, limit):
        return max(-limit, min(limit, value))

    def on_cmd(self, msg):
        safe = Twist()
        safe.linear.x = self._clamp(msg.linear.x, self.max_linear)
        safe.linear.y = self._clamp(msg.linear.y, self.max_linear)
        safe.angular.z = self._clamp(msg.angular.z, self.max_angular)

        self.publisher.publish(safe)
        self.last_cmd_time = self.get_clock().now()
        self.has_cmd = True
        self.watchdog_active = False

    def check_watchdog(self):
        if not self.has_cmd or self.watchdog_active:
            return
        elapsed = (self.get_clock().now() - self.last_cmd_time).nanoseconds / 1e9
        if elapsed > self.watchdog_timeout:
            self.publisher.publish(Twist())  # 全部字段为 0 → 停车
            self.watchdog_active = True
            self.get_logger().warn('看门狗超时：未收到新指令，已自动停车')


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
