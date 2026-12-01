#
# SPDX-License-Identifier: MIT
#
# Build-system tests for meta-ros#1205: target ament_cmake recipes must be
# configured against the *target* Python and NumPy headers. Run with:
#
#   oe-selftest -r ros_cross_python
#
# A successful build isn't enough evidence. With the native (x86-64)
# headers, 32-bit targets fail on pyport.h's LONG_BIT check, but NumPy has
# no such check: its type sizes are silently wrong, on any architecture
# whose sizes differ from the build host's. So these tests check what
# CMake's FindPython3 actually chose, which is wrong on every architecture
# if the bug is present, not just on 32-bit ones.

import os

from oeqa.selftest.case import OESelftestTestCase
from oeqa.utils.commands import bitbake, get_bb_vars

# A target ros_ament_cmake recipe that generates Python bindings
# (rosidl_generator_py, so FindPython3 with NumPy) and has no per-recipe
# python3targetconfig bbappend in meta-ros.
RECIPE = "unique-identifier-msgs"

CACHE_KEYS = ("_Python3_INCLUDE_DIR", "_Python3_NumPy_INCLUDE_DIR")


def read_cmake_cache(path):
    """Return {name: value} from a CMakeCache.txt."""
    cache = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith(("#", "//")) or "=" not in line:
                continue
            key, value = line.split("=", 1)
            cache[key.split(":", 1)[0]] = value
    return cache


class RosCrossPythonTest(OESelftestTestCase):

    def configure(self):
        """Configure RECIPE and return (bitbake vars, its CMake cache)."""
        bitbake("%s -c configure" % RECIPE)
        bb_vars = get_bb_vars(["B", "STAGING_DIR_HOST", "STAGING_DIR_NATIVE"], RECIPE)
        cache = read_cmake_cache(os.path.join(bb_vars["B"], "CMakeCache.txt"))
        for key in CACHE_KEYS:
            self.assertIn(key, cache, "FindPython3 didn't record %s; does %s "
                          "still generate Python bindings?" % (key, RECIPE))
        return bb_vars, cache

    def test_target_python_headers(self):
        """FindPython3 uses the target sysroot's Python and NumPy headers."""
        bb_vars, cache = self.configure()
        target = bb_vars["STAGING_DIR_HOST"] + "/"
        for key in CACHE_KEYS:
            self.assertTrue(cache[key].startswith(target),
                            "%s is %s, expected a path under %s"
                            % (key, cache[key], target))

    def test_upstream_still_needs_workaround(self):
        """Canary: without ros-cross-python, meta-ros still picks native headers.

        When this starts failing, meta-ros has fixed #1205 in
        ros_ament_cmake.bbclass: drop ros-cross-python.bbclass and this test.
        """
        self.write_config('INHERIT:remove = "ros-cross-python"\n')
        bb_vars, cache = self.configure()
        native = bb_vars["STAGING_DIR_NATIVE"] + "/"
        for key in CACHE_KEYS:
            self.assertTrue(cache[key].startswith(native),
                            "%s is %s: meta-ros no longer uses the native "
                            "headers, so ros-cross-python may be redundant"
                            % (key, cache[key]))
