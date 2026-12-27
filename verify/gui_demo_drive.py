#!/usr/bin/env python3
"""Demo: drive the diff robot with /cmd_vel so SLAM Toolbox builds a map in RViz."""
import math
import time
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist

# (duration_sec, linear_x, angular_z)
STEPS = [
    (3.0, 0.18, 0.0),
    (2.5, 0.0, 0.55),
    (2.5, 0.16, 0.0),
    (2.5, 0.0, -0.75),
    (2.5, 0.16, 0.0),
    (2.0, 0.0, 0.55),
    (1.5, 0.14, 0.0),
    (0.5, 0.0, 0.0),
]


class Driver(Node):
    def __init__(self):
        super().__init__("gui_demo_driver")
        self.pub = self.create_publisher(Twist, "/cmd_vel", 10)
        self.timer = self.create_timer(0.1, self.tick)
        self.start = time.monotonic()
        self.msg = Twist()
        self.done = False

    def tick(self):
        t = time.monotonic() - self.start
        acc = 0.0
        for dur, vx, wz in STEPS:
            if t < acc + dur:
                self.msg.linear.x = vx
                self.msg.angular.z = wz
                self.pub.publish(self.msg)
                return
            acc += dur
        self.msg.linear.x = 0.0
        self.msg.angular.z = 0.0
        self.pub.publish(self.msg)
        self.done = True


def main():
    rclpy.init()
    node = Driver()
    total = sum(s[0] for s in STEPS)
    print(f"Driving {total:.1f}s ...", flush=True)
    while rclpy.ok() and not node.done:
        rclpy.spin_once(node, timeout_sec=0.1)
    node.destroy_node()
    rclpy.shutdown()
    print("Drive finished.", flush=True)


if __name__ == "__main__":
    main()
