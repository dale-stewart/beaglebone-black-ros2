Follow-up: while writing SDK tests for this (see [my comment on #1205](https://github.com/ros/meta-ros/issues/1205#issuecomment-7322615622)), I verified the side note above and found two more SDK gaps. All of these are on wrynose, Lyrical, meta-ros `b24cf940a7`, with the SDK built with the package-list fixes from this issue.

### 1. `PYTHON3_NUMPY_INCLUDE_DIR` is stale, and interface packages don't build

The side note is confirmed. `ros-sdk-env` exports `PYTHON3_NUMPY_INCLUDE_DIR=$OECORE_TARGET_SYSROOT/usr/lib/python3.14/site-packages/numpy/core/include`, which doesn't exist. NumPy 2 installs its headers under `numpy/_core/include`.

It also matters less than it looks, because CMake's FindPython3 doesn't read that variable. The real problem shows up in any interface package. `rosidl_generate_interfaces()` fails:

```
Could NOT find Python3 (missing: Python3_NumPy_INCLUDE_DIRS NumPy) (found version "3.14.7")
```

FindPython3 locates NumPy by running the SDK's x86-64 `python3` and importing `numpy`. `ros-sdk-env` puts the target's site-packages first on `PYTHONPATH`, so that imports the target's ARM NumPy, which fails with `No module named 'numpy._core._multiarray_umath'`. Passing `-DPython3_NumPy_INCLUDE_DIR=$OECORE_TARGET_SYSROOT/usr/lib/python3.14/site-packages/numpy/_core/include` works around it.

### 2. Plain CMake (without colcon) can't find ROS packages

`find_package(ament_cmake)` fails with plain `cmake` in the SDK, though colcon works. colcon-ros copies `AMENT_PREFIX_PATH` into `CMAKE_PREFIX_PATH` itself. On Ubuntu, plain `cmake` finds `/opt/ros/<distro>` through `PATH`, but the SDK sets `AMENT_SKIP_SHELL_PATH=1`. `CMAKE_PREFIX_PATH="$AMENT_PREFIX_PATH" cmake ...` works around it.

### A possible fix for both

oe-core's `OEToolchainConfig.cmake` includes every `OEToolchainConfig.cmake.d/*.cmake` file under the SDK's `${OECORE_NATIVE_SYSROOT}/usr/share/cmake/`, so `nativesdk-ros-sdk-env` could install one there. I tested these two snippets by adding them to an installed Lyrical SDK:

```cmake
# Point FindPython3 at the target's NumPy headers
file(GLOB _ros_numpy_inc "$ENV{OECORE_TARGET_SYSROOT}/usr/lib/python3*/site-packages/numpy/_core/include")
if(_ros_numpy_inc)
    set(Python3_NumPy_INCLUDE_DIR "${_ros_numpy_inc}" CACHE PATH "Target NumPy headers")
endif()

# Let plain CMake find ROS packages, as colcon does via CMAKE_PREFIX_PATH
if(DEFINED ENV{AMENT_PREFIX_PATH})
    string(REPLACE ":" ";" _ros_prefixes "$ENV{AMENT_PREFIX_PATH}")
    list(APPEND CMAKE_PREFIX_PATH ${_ros_prefixes})
endif()
```

With them, and no extra arguments:
- an interface package builds with colcon, and its `CMakeCache.txt` has the target sysroot's `numpy/_core/include`
- a minimal `rclcpp` node builds with plain `cmake`, and the binary is 32-bit ARM

I only tested the snippets dropped into an installed SDK, not as a change to the `ros-sdk-env` recipe. A recipe could use `${PYTHON_BASEVERSION}` instead of the glob.

### Tests

These SDK tests cover this issue and the gaps above: [`ros_sdk.py`](https://github.com/dale-stewart/beaglebone-black-ros2/blob/124bb05/meta-bbb-ros/lib/oeqa/sdk/cases/ros_sdk.py), run with `bitbake <image> -c testsdk`. On current meta-ros:
- the environment and build tests fail without the package-list changes proposed above
- the interface-package test fails without the NumPy hint
- the plain-CMake tests fail without `CMAKE_PREFIX_PATH`

My copy passes the two hints explicitly, because it runs against the current SDK. With a fix in `ros-sdk-env`, those hints could be removed, and the tests would then check the fix.

---

*AI disclosure:* I used an AI coding assistant (Claude Code) to investigate these, write the tests and draft this comment. I reviewed the results. The build and test results are from my own builds.
