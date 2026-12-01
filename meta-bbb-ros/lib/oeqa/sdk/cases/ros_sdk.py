#
# SPDX-License-Identifier: MIT
#
# ROS 2 SDK tests, run with:
#
#   bitbake <image> -c populate_sdk
#   bitbake <image> -c testsdk          (needs IMAGE_CLASSES += "testimage")
#
# The tests are ordered by what they need from the SDK: first the ROS
# environment, then CMake finding ament_cmake, then building a C++ node,
# then Python and interface (message) packages. Each
# one skips if the SDK lacks the packages it needs, so the suite can run
# against SDKs with different package sets.

import os
import shutil
import subprocess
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

    def colcon_workspace(self, *packages):
        """Return a new colcon workspace containing the given fixtures."""
        ws = os.path.join(self.testdir, "ws")
        for name in packages:
            shutil.copytree(os.path.join(FILES_DIR, name), os.path.join(ws, "src", name))
        return ws

    def colcon_build(self, ws, cmake_args=""):
        cmd = "cd %s && colcon build --event-handlers console_direct+" % ws
        if cmake_args:
            cmd += " --cmake-args " + cmake_args
        return self._run(cmd)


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
        ws = self.colcon_workspace("ros_sdk_talker")
        self.colcon_build(ws)
        self.check_elf(os.path.join(ws, "install", "ros_sdk_talker", "lib",
                                    "ros_sdk_talker", "talker"))

    def test_cmake_build(self):
        src = self.copy_fixture("ros_sdk_talker")
        build = os.path.join(self.testdir, "build")
        self.plain_cmake("-S %s -B %s" % (src, build))
        self._run("cmake --build %s" % build)
        self.check_elf(os.path.join(build, "talker"))


class RosSdkPythonBuildTest(RosSdkTestCase):
    """Step 4: Python and interface (message) packages."""

    def setUp(self):
        super().setUp()
        self.ensure_host_package("python3-colcon-common-extensions")
        self.ensure_target_package("rclpy")

    def numpy_hint(self):
        # FindPython3 locates NumPy by running the SDK's (host) python3 with
        # "import numpy". ros-sdk-env puts the target's site-packages first
        # on PYTHONPATH, so that imports the target's NumPy, which can't
        # load on the host, and NumPy is reported missing. ros-sdk-env's own
        # PYTHON3_NUMPY_INCLUDE_DIR doesn't help: FindPython3 doesn't read
        # it, and it names numpy/core, which NumPy 2 renamed to numpy/_core.
        site = "%s/python%s/site-packages" % (self.td.get("libdir") or "/usr/lib",
                                             self.td.get("PYTHON_BASEVERSION"))
        return '-DPython3_NumPy_INCLUDE_DIR="$OECORE_TARGET_SYSROOT%s/numpy/_core/include"' % site

    def test_colcon_build_ament_python(self):
        ws = self.colcon_workspace("ros_sdk_py")
        self.colcon_build(ws)
        prefix = os.path.join(ws, "install", "ros_sdk_py")
        self.assertTrue(os.path.isfile(os.path.join(prefix, "lib", "ros_sdk_py", "talker")))
        site = os.path.join(prefix, "lib", "python%s" % self.td.get("PYTHON_BASEVERSION"),
                            "site-packages", "ros_sdk_py", "talker.py")
        self.assertTrue(os.path.isfile(site), "%s missing" % site)

    def test_colcon_build_interfaces(self):
        self.ensure_target_package("rosidl-default-generators")
        self.ensure_target_package("rosidl-generator-py")
        self.ensure_target_package("python3-numpy")
        ws = self.colcon_workspace("ros_sdk_interfaces")
        self.colcon_build(ws, self.numpy_hint())

        # FindPython3 must have used the target's Python and NumPy headers
        # (meta-ros#1205's bug, in the SDK instead of bitbake)
        sysroot = self._run('echo "$OECORE_TARGET_SYSROOT"').strip() + "/"
        cache = {}
        with open(os.path.join(ws, "build", "ros_sdk_interfaces", "CMakeCache.txt")) as f:
            for line in f:
                if "=" in line and not line.startswith(("#", "//")):
                    key, value = line.rstrip("\n").split("=", 1)
                    cache[key.split(":", 1)[0]] = value
        for key in ("_Python3_INCLUDE_DIR", "_Python3_NumPy_INCLUDE_DIR"):
            self.assertTrue(cache.get(key, "").startswith(sysroot),
                            "%s is %r, expected a path under %s" % (key, cache.get(key), sysroot))

        # The generated Python extension modules must be target binaries
        modules = []
        for root, _, files in os.walk(os.path.join(ws, "install", "ros_sdk_interfaces", "lib")):
            modules += [os.path.join(root, f) for f in files if f.endswith(".so")]
        self.assertTrue(any("_s__rosidl_typesupport_c" in m for m in modules), modules)
        for module in modules:
            self.check_elf(module)

    def test_sdk_still_needs_numpy_hint(self):
        """Canary: without the hint, NumPy isn't found (see numpy_hint).

        When this starts failing, the SDK finds NumPy by itself: drop
        numpy_hint() and this test.
        """
        self.ensure_target_package("rosidl-generator-py")
        self.ensure_target_package("python3-numpy")
        ws = self.colcon_workspace("ros_sdk_interfaces")
        with self.assertRaises(subprocess.CalledProcessError) as cm:
            self.colcon_build(ws)
        self.assertIn("missing: Python3_NumPy_INCLUDE_DIRS", cm.exception.output)
