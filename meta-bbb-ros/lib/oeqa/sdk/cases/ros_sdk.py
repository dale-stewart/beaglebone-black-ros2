#
# SPDX-License-Identifier: MIT
#
# ROS 2 SDK tests, run with:
#
#   bitbake <image> -c populate_sdk
#   bitbake <image> -c testsdk          (needs IMAGE_CLASSES += "testimage")
#
# The tests are ordered by what they need from the SDK: first the ROS
# environment, then CMake finding ament_cmake, then building a node. Each
# one skips if the SDK lacks the packages it needs, so the suite can run
# against SDKs with different package sets.

import os
import shutil
import tempfile
import unittest

from oeqa.sdk.case import OESDKTestCase
from oeqa.utils.subprocesstweak import errors_have_output
errors_have_output()

FILES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "files", "ros")


class RosSdkTestCase(OESDKTestCase):
    """Shared setup: skip unless the SDK contains ROS 2."""

    def setUp(self):
        self.distro = self.td.get("ROS_DISTRO")
        if not self.distro:
            raise unittest.SkipTest("Not a ROS SDK: ROS_DISTRO is unset")
        self.ensure_target_package("ament-cmake")
        self.ensure_host_package("cmake")
        self.testdir = tempfile.mkdtemp(prefix="ros-", dir=self.tc.sdk_dir)
        self.addCleanup(shutil.rmtree, self.testdir, ignore_errors=True)

    def plain_cmake(self, args):
        # colcon-ros copies AMENT_PREFIX_PATH into CMAKE_PREFIX_PATH before
        # running CMake. On Ubuntu, plain cmake finds /opt/ros/<distro>
        # through PATH instead, but the SDK keeps the target's bin/ off PATH
        # (AMENT_SKIP_SHELL_PATH=1), so without colcon the hint is needed.
        return self._run('CMAKE_PREFIX_PATH="$AMENT_PREFIX_PATH" cmake %s' % args)

    def copy_fixture(self, name):
        dest = os.path.join(self.testdir, name)
        shutil.copytree(os.path.join(FILES_DIR, name), dest)
        return dest


class RosSdkEnvironmentTest(RosSdkTestCase):
    """Step 0: sourcing the SDK sets up ROS (meta-ros#1920)."""

    def test_ros_environment(self):
        # nativesdk-ros-sdk-env sources the target's ROS setup script from
        # environment-setup-*. Without it these variables are empty.
        out = self._run('echo "$ROS_DISTRO"; echo "$AMENT_PREFIX_PATH"; '
                        'echo "$OECORE_TARGET_SYSROOT"')
        distro, ament_prefix_path, sysroot = (out.splitlines() + ["", "", ""])[:3]
        self.assertEqual(distro, self.distro,
                         "ROS_DISTRO isn't set by the SDK environment; "
                         "is nativesdk-ros-sdk-env in TOOLCHAIN_HOST_TASK?")
        # The ROS prefix must be the target sysroot's copy, not the host's
        ros_prefix = self.td.get("ros_prefix") or "/opt/ros/" + self.distro
        self.assertIn(os.path.normpath(sysroot + ros_prefix),
                      [os.path.normpath(p) for p in ament_prefix_path.split(":")])

    def test_cmake_finds_ament_cmake(self):
        src = self.copy_fixture("find_ament_cmake")
        self.plain_cmake("-S %s -B %s/build" % (src, self.testdir))


class RosSdkCppBuildTest(RosSdkTestCase):
    """Step 1: build an rclcpp node for the target (meta-ros#1920)."""

    def setUp(self):
        super().setUp()
        # rcutils exports ament_cmake_ros_core, so every rclcpp user needs it
        self.ensure_target_package("rclcpp")
        self.ensure_target_package("std-msgs")

    def test_colcon_build(self):
        self.ensure_host_package("python3-colcon-common-extensions")
        ws = os.path.join(self.testdir, "ws")
        os.makedirs(os.path.join(ws, "src"))
        shutil.copytree(os.path.join(FILES_DIR, "ros_sdk_talker"),
                        os.path.join(ws, "src", "ros_sdk_talker"))
        self._run("cd %s && colcon build --event-handlers console_direct+" % ws)
        self.check_elf(os.path.join(ws, "install", "ros_sdk_talker", "lib",
                                    "ros_sdk_talker", "talker"))

    def test_cmake_build(self):
        src = self.copy_fixture("ros_sdk_talker")
        build = os.path.join(self.testdir, "build")
        self.plain_cmake("-S %s -B %s" % (src, build))
        self._run("cmake --build %s" % build)
        self.check_elf(os.path.join(build, "talker"))
