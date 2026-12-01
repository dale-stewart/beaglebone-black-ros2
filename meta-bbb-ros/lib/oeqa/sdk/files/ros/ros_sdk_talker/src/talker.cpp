// Minimal rclcpp publisher used by the ROS SDK tests.
#include <chrono>
#include <memory>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/string.hpp"

using namespace std::chrono_literals;

int main(int argc, char ** argv)
{
  rclcpp::init(argc, argv);
  auto node = rclcpp::Node::make_shared("ros_sdk_talker");
  auto pub = node->create_publisher<std_msgs::msg::String>("chatter", 10);
  auto timer = node->create_wall_timer(1s, [pub]() {
      std_msgs::msg::String msg;
      msg.data = "hello from the ROS SDK";
      pub->publish(msg);
    });
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
