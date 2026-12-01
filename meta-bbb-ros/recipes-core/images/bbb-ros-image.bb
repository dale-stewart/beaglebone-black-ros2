# ROS 2 Lyrical image for the BeagleBone Black (AM335x, Cortex-A8, 512 MB RAM).
#
# Builds on meta-ros's ros-image-core (core-image-minimal + ros-core) and
# wires the ROS 2 cross-development packages into populate_sdk, so
#   bitbake bbb-ros-image -c populate_sdk
# yields an SDK with colcon, ament and the rosidl generators.

require recipes-core/images/ros-image-core.bb

SUMMARY = "ROS 2 image for BeagleBone Black"
DESCRIPTION = "${SUMMARY}"

IMAGE_FEATURES += "ssh-server-openssh"

IMAGE_INSTALL:append = " \
    bbb-ros-env \
    bbb-usb-net \
    demo-nodes-cpp \
    demo-nodes-py \
    example-interfaces \
    kernel-modules \
"

# Leave some room on the rootfs for logs / your own nodes (KiB)
IMAGE_ROOTFS_EXTRA_SPACE = "262144"

# --- SDK -----------------------------------------------------------------
# ROS_SDK_HOST_PACKAGES / ROS_SDK_TARGET_PACKAGES come from
# meta-ros2-lyrical/conf/ros-distro/include/lyrical/ros-sdk.inc
TOOLCHAIN_HOST_TASK:append = " ${ROS_SDK_HOST_PACKAGES}"
TOOLCHAIN_TARGET_TASK:append = " ${ROS_SDK_TARGET_PACKAGES}"

# Lyrical's ros-sdk.inc (meta-ros wrynose @ b24cf94) lacks fixes that Jazzy's
# got. Without nativesdk-ros-sdk-env the SDK never sources the target's
# /opt/ros/lyrical/setup.bash, so colcon/CMake can't find ament_cmake.
# ament-cmake-ros-core is new in Lyrical: rcutils (so everything using
# rclcpp) exports it as a CMake dependency, but it isn't in the list.
# Drop these once upstream catches up.
TOOLCHAIN_HOST_TASK:append = " nativesdk-ros-sdk-env"
TOOLCHAIN_TARGET_TASK:append = " \
    ament-cmake-ros-core \
    ament-cmake-cppcheck \
    ament-cppcheck \
    ament-cpplint \
    ament-lint-cmake \
    ament-lint-common \
    ament-uncrustify \
    ament-xmllint \
    pluginlib \
    python-cmake-module \
"
