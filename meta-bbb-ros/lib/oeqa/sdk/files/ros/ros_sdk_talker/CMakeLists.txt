cmake_minimum_required(VERSION 3.20)
project(ros_sdk_talker CXX)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)

add_executable(talker src/talker.cpp)
target_link_libraries(talker PRIVATE rclcpp::rclcpp ${std_msgs_TARGETS})

install(TARGETS talker DESTINATION lib/${PROJECT_NAME})

ament_package()
