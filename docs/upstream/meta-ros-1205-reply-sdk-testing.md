Thanks, that scope makes sense. Here's some feedback on what to test, based on a small first cut I built in my own layer to try the idea.

### Grow the suite test-first, one issue at a time

Since defining the scope is the hard part, I'd suggest not defining all of it up front. Instead, build the suite incrementally, starting from known issues:

1. For an open issue, write a test that **fails** on current meta-ros, for the reason the issue describes.
2. The fix is done when that test **passes**, and the rest of the suite still passes too.
3. The test stays in the suite as a regression test, so the suite grows with each issue.

That gives coverage where it's needed now, and a framework to extend. The broader items, such as SDK variants, the tutorials, the OEROS containers or colcon-buildx, can be added the same way as each becomes a priority: start with a test that fails until that case works.

For #1205, that means a test that fails on meta-ros today and passes once `ros_ament_cmake.bbclass` uses `python3targetconfig`. The rest of the suite then shows whether the change caused new failures, which is the evidence you want before making it. I checked my issue-specific tests this way, failing without the fix and passing with it:
- the #1920 SDK tests, against SDKs with each missing package left out
- the #1205 header check, with my workaround class disabled
- the NumPy round trip, against a module built with the wrong headers

Where my layer works around an upstream bug, I also added a "canary" test that fails once upstream fixes it, so I know when to drop the workaround.

### Use oeqa, so the tests live in the layer

oe-core's test framework already covers both halves of what you described, and it finds test cases in any layer's `lib/oeqa/` directory:

- **SDK tests**, run with `bitbake <image> -c testsdk`. `OESDKTestCase` installs the SDK in a temp dir and provides `ensure_target_package()` (to skip a test when the SDK lacks a package, so one suite can run across distros and SDK variants) and `check_elf()` (to check that output was built for the target).
- **Build-system tests**, run with `oe-selftest`. These suit #1205 itself, because they can inspect what bitbake configured, not just whether it built.

My first cut covers the two bugs I hit, as [`ros_sdk.py`](https://github.com/dale-stewart/beaglebone-black-ros2/blob/124bb05/meta-bbb-ros/lib/oeqa/sdk/cases/ros_sdk.py) and [`ros_cross_python.py`](https://github.com/dale-stewart/beaglebone-black-ros2/blob/124bb05/meta-bbb-ros/lib/oeqa/selftest/cases/ros_cross_python.py):

| Test | Checks |
|---|---|
| `test_ros_environment` | Sourcing the SDK sets `ROS_DISTRO`, and `AMENT_PREFIX_PATH` points into the target sysroot |
| `test_cmake_finds_ament_cmake` | Plain `cmake` finds `ament_cmake` |
| `test_colcon_build`, `test_cmake_build` | A minimal `rclcpp` node builds with colcon and with plain CMake, and `check_elf()` passes |
| `test_target_python_headers` (selftest) | For `unique-identifier-msgs`, the `_Python3_INCLUDE_DIR` and `_Python3_NumPy_INCLUDE_DIR` in `CMakeCache.txt` are under the target sysroot |

To check that the SDK tests actually detect the problems in #1920, I ran them against SDKs built with each missing package left out. Without `ament-cmake-ros-core`, the environment tests pass and both build tests fail. Without `nativesdk-ros-sdk-env`, all four fail. Each failure shows the same error the issue reports.

### Suggestions for the scope

1. **For #1205, check the configured paths, not only the build result.** As in my earlier comment, the NumPy headers have no `#error` equivalent, so a build can succeed and still be wrong. The `CMakeCache.txt` check catches that. It's also architecture-independent: the paths are wrong on 64-bit targets too, even though nothing fails there. So it can run on whatever `MACHINE` CI already builds, before and after the `python3targetconfig` change, and again with the per-recipe bbappends removed.
2. **Test plain CMake as well as colcon, as you suggested.** It found something. In the SDK, plain `cmake` can't find any ROS package unless `CMAKE_PREFIX_PATH` is set. colcon-ros copies `AMENT_PREFIX_PATH` into `CMAKE_PREFIX_PATH` itself. On Ubuntu, plain `cmake` finds `/opt/ros/<distro>` through `PATH`, but the SDK sets `AMENT_SKIP_SHELL_PATH=1`. With `CMAKE_PREFIX_PATH="$AMENT_PREFIX_PATH"`, plain CMake builds work. Whether `ros-sdk-env` should export that is your call, but users of plain CMake will hit it.
3. **Order the SDK tests from cheapest to most expensive.** Environment, then CMake configure only, then a C++ node, then Python and interface packages, then the tutorials. The cheap tests show *why* a later one fails. Building `ros-core` from source is the expensive end and could be opt-in.
4. **One practical note for CI:** `oe-selftest` refuses to run with `rm_work` enabled, and also requires `SANITY_TESTED_DISTROS` to be unset, which poky sets.

### Python packages in the SDK, and the runtime side of #1205

I then tested Python and interface packages in the SDK, and ran the results on the board. Three findings:

1. **An interface package can't be built in the SDK as-is.** `rosidl_generate_interfaces()` fails with `Could NOT find Python3 (missing: Python3_NumPy_INCLUDE_DIRS NumPy)`. FindPython3 locates NumPy by running the SDK's x86-64 `python3` and importing `numpy`. `ros-sdk-env` puts the target's site-packages first on `PYTHONPATH`, so that imports the target's ARM NumPy, which can't load on the host. Passing `-DPython3_NumPy_INCLUDE_DIR=$OECORE_TARGET_SYSROOT/usr/lib/python3.14/site-packages/numpy/_core/include` fixes it. `ros-sdk-env` also exports `PYTHON3_NUMPY_INCLUDE_DIR`, but FindPython3 doesn't read that variable, and its value names `numpy/core`, which doesn't exist with NumPy 2. That confirms the side note I left unverified in #1920.
2. **In the SDK, the Python headers themselves are correct.** `_Python3_INCLUDE_DIR` is the target sysroot's, so the `pyport.h` part of #1205 is specific to bitbake builds.
3. **Wrong NumPy headers break at runtime, not at build time.** To check this, I built the same interface package against the SDK host's x86-64 NumPy headers, which is what #1205 does in bitbake. It built cleanly. On the BeagleBone Black, the first conversion of a message with an `int64[2]` field aborted:

   ```
   _numbers_s.c:93: ros_sdk_interfaces__msg__numbers__convert_from_py: Assertion `PyArray_TYPE(seq_field) == NPY_INT64' failed.
   ```

   Built against the target's headers, the same serialize/deserialize round trip passes on the board, with the exact CDR bytes expected. `int64` is the type whose NumPy type code differs between x86-64 (`long`) and 32-bit ARM (`long long`). In the failing build, the message's `float64` array converted before the `int64` one aborted. So a runtime test for #1205 needs a message with a fixed-size `int64` array, and none of the messages in my image (`ros-core` plus common interfaces) have one.

For the runtime tests I used oe-core's `testimage`. With `TEST_TARGET = "simpleremote"`, the same tests run over SSH on real hardware as on QEMU, so a 32-bit board or `qemuarm` both work. My runtime tests ([`ros_runtime.py`](https://github.com/dale-stewart/beaglebone-black-ros2/blob/124bb05/meta-bbb-ros/lib/oeqa/runtime/cases/ros_runtime.py)) check that `rclpy` imports, that C++ and Python nodes hear each other in both directions, and the NumPy round trip ([`numpy_roundtrip.py`](https://github.com/dale-stewart/beaglebone-black-ros2/blob/124bb05/meta-bbb-ros/lib/oeqa/files/ros/numpy_roundtrip.py)).

---

*AI disclosure:* I used an AI coding assistant (Claude Code) to design and write these tests and to draft this comment. I reviewed the results. The test results are from my own builds and BeagleBone Black.
