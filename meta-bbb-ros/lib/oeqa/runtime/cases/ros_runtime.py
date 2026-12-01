#
# SPDX-License-Identifier: MIT
#
# ROS 2 runtime tests on the target, run with:
#
#   bitbake <image> -c testimage     (needs IMAGE_CLASSES += "testimage")
#
# They run over SSH, so they work on QEMU or, with TEST_TARGET =
# "simpleremote", on real hardware (see kas/test-board.yml).
#
# Python-to-C++ and C++-to-Python messaging checks the two client
# libraries interoperate. The NumPy round trip covers the runtime side of
# meta-ros#1205: message modules built against another architecture's
# NumPy headers build fine but abort when converting int64 arrays.

import os

from oeqa.core.decorator.depends import OETestDepends
from oeqa.runtime.case import OERuntimeTestCase
from oeqa.runtime.decorator.package import OEHasPackage

FILES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "files", "ros")
REMOTE_DIR = "/tmp/oeqa-ros"

# Discovery on a single-core target can take a while
TIMEOUT = 90


class RosRuntimeTest(OERuntimeTestCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.distro = cls.td.get("ROS_DISTRO")
        cls.prefix = cls.td.get("ros_prefix") or "/opt/ros/%s" % cls.distro
        cls.tc.target.run("mkdir -p %s" % REMOTE_DIR)
        for name in ("listen_once.py", "numpy_roundtrip.py"):
            cls.tc.target.copyTo(os.path.join(FILES_DIR, name), REMOTE_DIR)

    def ros(self, cmd, timeout=TIMEOUT):
        """Run cmd on the target with the ROS environment loaded."""
        status, output = self.target.run(
            ". %s/setup.sh; cd %s; %s" % (self.prefix, REMOTE_DIR, cmd), timeout=timeout)
        return status, output

    def assertRos(self, cmd, expect, timeout=TIMEOUT):
        status, output = self.ros(cmd, timeout)
        self.assertEqual(status, 0, "%s failed (%s):\n%s" % (cmd, status, output))
        self.assertIn(expect, output, "%s:\n%s" % (cmd, output))
        return output

    @OETestDepends(["ssh.SSHTest.test_ssh"])
    @OEHasPackage(["rclpy"])
    def test_rclpy_import(self):
        self.assertRos('python3 -c "import rclpy; print(\'rclpy ok\')"', "rclpy ok")

    @OETestDepends(["ros_runtime.RosRuntimeTest.test_rclpy_import"])
    @OEHasPackage(["demo-nodes-cpp"])
    @OEHasPackage(["example-interfaces"])
    def test_cpp_talker_python_listener(self):
        self.assertRos(
            "%s/lib/demo_nodes_cpp/talker >/dev/null 2>&1 & T=$!; "
            "python3 listen_once.py chatter example_interfaces.msg String %d; rc=$?; "
            "kill $T; wait $T 2>/dev/null; exit $rc" % (self.prefix, TIMEOUT - 10),
            "received: Hello World")

    @OETestDepends(["ros_runtime.RosRuntimeTest.test_rclpy_import"])
    @OEHasPackage(["demo-nodes-cpp"])
    @OEHasPackage(["demo-nodes-py"])
    def test_python_talker_cpp_listener(self):
        # Poll the C++ listener's log for its "I heard" line
        self.assertRos(
            "%s/lib/demo_nodes_cpp/listener > listener.log 2>&1 & L=$!; "
            "%s/lib/demo_nodes_py/talker >/dev/null 2>&1 & T=$!; "
            "i=0; while ! grep -q 'I heard' listener.log && [ $i -lt %d ]; do "
            "sleep 1; i=$((i+1)); done; "
            "kill $T $L; wait $T $L 2>/dev/null; cat listener.log; "
            "grep -q 'I heard' listener.log" % (self.prefix, self.prefix, TIMEOUT - 10),
            "I heard")

    @OETestDepends(["ros_runtime.RosRuntimeTest.test_rclpy_import"])
    @OEHasPackage(["sensor-msgs"])
    @OEHasPackage(["unique-identifier-msgs"])
    @OEHasPackage(["python3-numpy"])
    def test_numpy_roundtrip(self):
        self.assertRos("python3 numpy_roundtrip.py builtin", "OK")
