#!/usr/bin/env python3

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32MultiArray
import serial


class UnifiedSerialNode(Node):
    def __init__(self):
        super().__init__('unified_serial_node')

        # ---------------- PARAMETERS ----------------
        self.declare_parameter('port', '/dev/ttyACM0')
        self.declare_parameter('baudrate', 115200)

        port = self.get_parameter('port').value
        baud = self.get_parameter('baudrate').value

        # ---------------- SERIAL / SIM MODE ----------------
        try:
            self.ser = serial.Serial(port, baud, timeout=0.1)
            self.simulation = False
            self.get_logger().info(f"✅ Connected to Pico on {port}")
        except Exception as e:
            self.ser = None
            self.simulation = True
            self.get_logger().warn(
                "⚠️ Pico not detected → RUNNING IN SIMULATION MODE")

        # ---------------- ROS INTERFACES ----------------
        self.enc_pub = self.create_publisher(
            Int32MultiArray, '/wheel_encoders', 10)

        self.create_subscription(
            Twist, '/cmd_vel', self.cmd_vel_callback, 10)

        self.timer = self.create_timer(0.02, self.read_from_pico)  # 50 Hz

        self.last_cmd = 'S'

    # ---------------- CMD_VEL CALLBACK ----------------
    def cmd_vel_callback(self, msg):
        linear = msg.linear.x
        angular = msg.angular.z

        cmd = 'S'
        if linear > 0.1:
            cmd = 'F'
        elif linear < -0.1:
            cmd = 'B'
        elif angular > 0.1:
            cmd = 'L'
        elif angular < -0.1:
            cmd = 'R'

        if cmd == self.last_cmd:
            return

        self.last_cmd = cmd

        if self.simulation:
            self.get_logger().info(f"[SIM] cmd_vel → {cmd}")
        else:
            self.ser.write(cmd.encode())

    # ---------------- READ ENCODERS ----------------
    def read_from_pico(self):
        msg = Int32MultiArray()

        # ---- SIMULATION MODE ----
        if self.simulation:
            msg.data = [10, 10]   # fake encoder ticks
            self.enc_pub.publish(msg)
            return

        # ---- REAL HARDWARE ----
        if self.ser and self.ser.in_waiting > 0:
            try:
                line = self.ser.readline().decode().strip()
                if line.startswith('E:'):
                    _, left, right = line.split(':')
                    msg.data = [int(left), int(right)]
                    self.enc_pub.publish(msg)
            except Exception:
                pass


def main(args=None):
    rclpy.init(args=args)
    node = UnifiedSerialNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
