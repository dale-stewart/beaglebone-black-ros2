Still reproduces on **wrynose + Lyrical** (meta-ros `b24cf940`, Yocto 6.0.4, CMake 4.3.1), `MACHINE = beaglebone-yocto` (Cortex-A8, `arm-poky-linux-gnueabi`). In my build, `unique-identifier-msgs` and `rmw-dds-common` failed the same way:

```
recipe-sysroot-native/usr/include/python3.14/pyport.h:429:2: error: #error "LONG_BIT definition appears wrong for platform (bad gcc/glibc config?)."
```

### Root cause

`ros_ament_cmake.bbclass` inherits `python3native`, so CMake's `FindPython3` runs the **native** `python3.14-config` and caches the native include dirs. It still finds the **target** `libpython`, because the library search goes through `CMAKE_FIND_ROOT_PATH`. From `CMakeCache.txt`:

```
_Python3_CONFIG:INTERNAL           = .../recipe-sysroot-native/usr/bin/python3.14-config
_Python3_INCLUDE_DIR:INTERNAL      = .../recipe-sysroot-native/usr/include/python3.14
_Python3_NumPy_INCLUDE_DIR:INTERNAL= .../recipe-sysroot-native/usr/lib/python3.14/site-packages/numpy/_core/include
_Python3_LIBRARY_RELEASE:INTERNAL  = .../recipe-sysroot/usr/lib/libpython3.14.so
```

So every target ament_cmake package with Python bindings is compiled against x86_64 Python headers. On 64-bit targets (aarch64, x86-64) this goes unnoticed because the type sizes match. On 32-bit targets, Python's `pyport.h` catches the mismatch.

NumPy is affected the same way, but nothing catches it. The native and target `_numpyconfig.h` disagree:

| | x86_64 native | armv7 target |
|---|---|---|
| `NPY_SIZEOF_LONG` | 8 | 4 |
| `NPY_SIZEOF_INTP` | 8 | 4 |
| `NPY_SIZEOF_PY_INTPTR_T` | 8 | 4 |

NumPy has no equivalent `#error`, so a package that uses the NumPy C API could build cleanly and still have the wrong ABI on 32-bit targets.

This also answers "how did 32-bit builds ever work?": they never did for packages with `rosidl_generator_py` output. Builds without Python bindings, or with them stripped, never touch these headers.

### Existing per-recipe workarounds

meta-ros already patches this one recipe at a time. On wrynose, `meta-ros2-lyrical/recipes-bbappends` has 13 bbappends that add `inherit python3targetconfig`, including `rclpy`, `rosidl-generator-py`, `rosbag2-py`, `tf2-py` and `image-transport-py`. Each new package that generates Python bindings hits the bug again until it gets its own bbappend. That suggests fixing it once in the class.

### Proposed fix

Make the change from the earlier comment in `meta-ros2/classes/ros_ament_cmake.bbclass`: replace `python3native` with `python3targetconfig`. That class inherits `python3native`, adds a `python3` DEPENDS for target builds, and puts the target `python3-config` on `PATH` for configure/compile/install, so `FindPython3` gets target paths. The 13 per-recipe bbappends then become redundant.

An alternative that doesn't change which `python3-config` runs is to pass the CMake hints explicitly, for target builds only:

```
EXTRA_OECMAKE:append:class-target = " \
    -DPython3_INCLUDE_DIR=${STAGING_INCDIR}/python${PYTHON_BASEVERSION} \
    -DPython3_NumPy_INCLUDE_DIR=${STAGING_LIBDIR}/python${PYTHON_BASEVERSION}/site-packages/numpy/_core/include \
"
```

I'm using this second approach as a global class in my own layer: [`ros-cross-python.bbclass`](https://github.com/dale-stewart/beaglebone-black-ros2/blob/4705d5a72634141768eead3d86b3c6678aea2f78/meta-bbb-ros/classes/ros-cross-python.bbclass). It is enabled via `INHERIT` and applies only to target-side `ros_ament_cmake` recipes. With it, the full `ros-core` image and the `populate_sdk` build for Lyrical complete on beaglebone-yocto, and `demo_nodes_cpp talker` runs on the board.

---

*AI disclosure:* I used an AI coding assistant (Claude Code) to diagnose this, write the workaround class, and draft this comment. I reviewed the results. The build results and the on-board test are from my own build and BeagleBone Black.
