"""Wait for one message on a topic and print its data field.

Usage: python3 listen_once.py <topic> <module> <type> <timeout-seconds>
       e.g. listen_once.py chatter example_interfaces.msg String 60
Exits 0 after printing "received: <data>", or 1 on timeout.
"""
import importlib
import sys
import time

import rclpy

topic, module, name, timeout = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4])
Msg = getattr(importlib.import_module(module), name)

rclpy.init()
node = rclpy.create_node("listen_once")
received = []
node.create_subscription(Msg, topic, lambda m: received.append(m.data), 10)

deadline = time.monotonic() + timeout
while not received and time.monotonic() < deadline:
    rclpy.spin_once(node, timeout_sec=0.5)

node.destroy_node()
rclpy.shutdown()
if received:
    print("received: %s" % received[0])
    sys.exit(0)
print("timed out after %ss waiting on %s" % (timeout, topic))
sys.exit(1)
