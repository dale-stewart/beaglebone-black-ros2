<!--
Title: ros-sdk.inc for Kilted, Lyrical and Rolling lacks the Jazzy SDK fixes: colcon in the SDK can't find ament_cmake
Repo:  ros/meta-ros
-->

**Describe the bug**

The SDK produced by `populate_sdk` for ROS 2 Lyrical can't build a minimal `rclcpp` package with colcon. `ros-sdk.inc` for Kilted, Lyrical and Rolling is missing fixes that were added only to Jazzy's copy:

- e65d6a673c `[jazzy} ros-sdk.inc: Add nativesdk-ros-sdk-env`
- f20ab2c070 `{jazzy} ros-sdk.inc: Add missing SDK packages for host and target`
- 9c8c1dbda8 `{jazzy} ros-sdk.inc: Add missing line continuation`

The current heads of `wrynose`, `blacksail` and `master` all have the same gap:

| `ros-sdk.inc` | `nativesdk-ros-sdk-env` | `pluginlib`, ament lint packages | `ament-cmake-ros-core` |
|---|---|---|---|
| jazzy | yes | yes | n/a (no recipe) |
| kilted | **no** | **no** | **no** (recipe exists) |
| lyrical | **no** | **no** | **no** (recipe exists) |
| rolling | **no** | **no** | **no** (recipe exists) |

Kilted, Lyrical and Rolling also need `ament-cmake-ros-core`, which Jazzy doesn't have. `rcutils` exports it as a CMake dependency, so every package that uses `rclcpp` needs it in the SDK.

**To Reproduce**

wrynose, meta-ros `b24cf940a7` (current `wrynose` head), Yocto 6.0.4, `MACHINE = beaglebone-yocto`, Lyrical. The image adds the usual SDK lists:

```
TOOLCHAIN_HOST_TASK:append = " ${ROS_SDK_HOST_PACKAGES}"
TOOLCHAIN_TARGET_TASK:append = " ${ROS_SDK_TARGET_PACKAGES}"
```

Build with `bitbake <image> -c populate_sdk`, install the SDK, source `environment-setup-*`, then run `colcon build` on a package with `find_package(ament_cmake)` and `find_package(rclcpp)`.

**Errors, in order**

1. Without `nativesdk-ros-sdk-env`, the SDK environment never sources `/opt/ros/lyrical/setup.bash`, so `CMAKE_PREFIX_PATH` / `AMENT_PREFIX_PATH` don't include the ROS prefix:

   ```
   CMake Error at CMakeLists.txt:3 (find_package):
     Could not find a package configuration file provided by "ament_cmake"
   ```

2. With `nativesdk-ros-sdk-env` added, `ament_cmake` is found, but `rclcpp`'s dependency chain fails:

   ```
   CMake Error at .../opt/ros/lyrical/share/rcutils/cmake/ament_cmake_export_dependencies-extras.cmake:21 (find_package):
     Could not find a package configuration file provided by "ament_cmake_ros_core"
   Call Stack (most recent call first, abbreviated):
     .../rcutils/cmake/rcutilsConfig.cmake:41 (include)
     .../rosidl_runtime_c/... -> .../builtin_interfaces/... -> .../rclcpp/cmake/rclcppConfig.cmake:41 (include)
   ```

3. With `ament-cmake-ros-core` also added to the target packages, the package configures and cross-compiles. The output is an `ELF 32-bit LSB pie executable, ARM, EABI5`. Copied to the BeagleBone Black running the matching image, it runs as node `/bbb_talker`, and `ros2 topic echo /chatter --once` on the board receives its message (`data: hello from BBB`).

**Proposed fix**

Bring the Kilted, Lyrical and Rolling `ros-sdk.inc` files in line with Jazzy, and add `ament-cmake-ros-core`:

```
ROS_SDK_HOST_PACKAGES:  + nativesdk-ros-sdk-env
ROS_SDK_TARGET_PACKAGES:+ ament-cmake-ros-core
                        + ament-cmake-cppcheck ament-cppcheck ament-cpplint
                          ament-lint-cmake ament-lint-common ament-uncrustify
                          ament-xmllint pluginlib python-cmake-module
```

Two entries in Jazzy's list should *not* be copied, because Lyrical has no recipes for them: `ament-cmake-export-interfaces` and `fastrtps-cmake-module`. I haven't checked those two for Kilted or Rolling. Jazzy's `nativesdk-cmake` entry is redundant: oe-core's `nativesdk-packagegroup-sdk-host` already pulls in cmake.

Only `nativesdk-ros-sdk-env` and `ament-cmake-ros-core` were *required* for the test above. I added the lint packages and `pluginlib` to match Jazzy and haven't tested them individually. For Kilted and Rolling I only compared the lists; I didn't build them.

My workaround, which appends these packages in my image recipe: [`bbb-ros-image.bb`](https://github.com/dale-stewart/beaglebone-black-ros2/blob/6e8e41f51d1f451c800cfa4e7c6c5319175757f8/meta-bbb-ros/recipes-core/images/bbb-ros-image.bb).

**Side note (not verified):** `ros-sdk-env_1.0.bb` exports `PYTHON3_NUMPY_INCLUDE_DIR=.../site-packages/numpy/core/include`. NumPy 2.x installs its headers under `numpy/_core/include`, so that path may be stale. It didn't affect the test above.

---

*AI disclosure:* I used an AI coding assistant (Claude Code) to diagnose this and draft this issue. I reviewed the results. The build and SDK results, and the on-board test, are from my own builds and BeagleBone Black.
