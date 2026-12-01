"""Minimal rclpy publisher used by the ROS SDK tests."""
import rclpy
from std_msgs.msg import String


def main():
    rclpy.init()
    node = rclpy.create_node("ros_sdk_py_talker")
    pub = node.create_publisher(String, "chatter", 10)

    def publish():
        pub.publish(String(data="hello from the ROS SDK (Python)"))

    node.create_timer(1.0, publish)
    rclpy.spin(node)


if __name__ == "__main__":
    main()
