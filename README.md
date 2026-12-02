# BeagleBone Black + ROS 2 Lyrical (Yocto Wrynose + meta-ros)

Yocto 6.0.4 "Wrynose" (LTS), `MACHINE = beaglebone-yocto` (mainline
linux-yocto + U-Boot, armv7 Cortex-A8 NEON hard-float), `poky` distro with
systemd, and ROS 2 Lyrical (LTS) from [meta-ros](https://github.com/ros/meta-ros).
Builds run natively with [kas](https://kas.readthedocs.io/). `build.sh`
installs kas into `.venv/` on first use.

| File | Purpose |
| --- | --- |
| `kas/bbb-ros2.yml` | Pinned layers, machine and local.conf settings |
| `kas/selftest.yml` | Overlay for `oe-selftest` (turns off `rm_work`) |
| `kas/test-board.yml` | Overlay that runs the runtime tests on the board over SSH |
| `meta-bbb-ros/` | `bbb-ros-image`: `ros-image-core` + SSH + demo nodes, and ROS SDK packages for `populate_sdk` |
| `build.sh` | Wrapper around kas |
| `mutants/`, `tools/mutate` | Mutation testing of the build configuration (see Tests) |
| `host/` | PC-side files: AppArmor profile for bitbake, `bbb-ros` SSH wrapper, `install-ros2` |

## Host setup (Ubuntu 26.04)

Install the [Yocto build host packages](https://docs.yoctoproject.org/wrynose/ref-manual/system-requirements.html#required-packages-for-the-build-host).
On an Ubuntu 26.04 desktop, these were the ones still missing:

```bash
sudo apt install chrpath diffstat lz4 python3-git python3-subunit
```

Bitbake also needs unprivileged user namespaces, which Ubuntu restricts
through AppArmor by default. Allow them for bitbake only:

```bash
sudo install -m 644 host/apparmor-bitbake /etc/apparmor.d/bitbake
sudo apparmor_parser -r /etc/apparmor.d/bitbake
```

## Build

```bash
./build.sh          # image
./build.sh sdk      # SDK
./build.sh shell    # bitbake shell
./build.sh checkout # only clone/update the layers
./build.sh test-sdk # ROS SDK tests (see Tests)
./build.sh selftest # ROS build-system tests (see Tests)
./build.sh test-board # ROS runtime tests on the board (see Tests)
```

Extra arguments go to bitbake. For example, `./build.sh image -k` keeps
building past a failed task so you see every failure in one run.

The build directory is `build/`. Downloads and sstate are kept in `cache/`. A first build takes several hours and
100+ GB of disk.

Outputs are written to `build/tmp/deploy/`:
- `images/beaglebone-yocto/bbb-ros-image-lyrical-beaglebone-yocto.rootfs.wic.zst` (+ `.wic.bmap`)
- `sdk/poky-glibc-x86_64-bbb-ros-image-lyrical-cortexa8hf-neon-beaglebone-yocto-toolchain-*.sh`

## Flash and boot

Install bmaptool (`sudo apt install bmaptool`), put the microSD card in
your PC and find its device with `lsblk`. Writing to the wrong device
erases it. Unmount any partitions your desktop auto-mounted, then write
the image:

```bash
udisksctl unmount -b /dev/sdX1   # and /dev/sdX2, if mounted
sudo bmaptool copy build/tmp/deploy/images/beaglebone-yocto/bbb-ros-image-lyrical-beaglebone-yocto.rootfs.wic.zst /dev/sdX
```

bmaptool uses the `.wic.bmap` next to the image to skip empty space.
"Device or resource busy" means a partition is still mounted. "No medium
found" means the reader doesn't see the card; reseat it. Without bmaptool,
`zstdcat <image>.wic.zst | sudo dd of=/dev/sdX bs=4M conv=fsync status=progress`
also works, more slowly.

To boot from the SD card, remove power, insert the card, then hold the
**S2 (boot)** button (near the SD slot) while applying power. Release it
after a few seconds. Otherwise the board boots from eMMC. Root login has
no password (see the `dev` block in `kas/bbb-ros2.yml`, and remove it
before deploying).

After a reflash the board has a new SSH host key, so clear the old one
with `ssh-keygen -R 192.168.7.2`.

### Serial console

The serial console is on the 6-pin J1 header at 115200 8N1. With an FTDI
TTL-232R-3V3 cable (3.3 V; the BBB's pins aren't 5 V tolerant), pin 1 is
the one marked with a white dot, next to the barrel jack:

| TTL-232R wire | BBB J1 pin |
| --- | --- |
| Black (GND) | 1 |
| Orange (TXD) | 4 (RX) |
| Yellow (RXD) | 5 (TX) |

Leave the red (5 V) wire unconnected. The cable shows up as
`/dev/ttyUSB0`:

```bash
sudo screen /dev/ttyUSB0 115200
```

Connect before powering the board to see U-Boot and the kernel boot. To
exit, press **Ctrl-A**, **k**, then **y**. **Ctrl-A**, **d** only detaches,
leaving `screen` holding the port (reattach with `sudo screen -r`). To
drop the `sudo`, add yourself to the `dialout` group with
`sudo usermod -aG dialout $USER`, then log out and back in.

### Running ROS

Login shells (serial console or `ssh root@192.168.7.2`) already have the
ROS environment, so there's no `setup.sh` to source:

```bash
# on the board
ros2 run demo_nodes_cpp talker
```

`ros2` is a Python program and the BBB's Cortex-A8 is slow to start
Python, so the first line can take 10–30 seconds. Running the binary
directly, `/opt/ros/lyrical/lib/demo_nodes_cpp/talker`, starts at once.
To watch the topic, open a second login over SSH (the serial port allows
only one) and run `ros2 topic echo /chatter`.

The environment comes from the `bbb-ros-env` package. `/etc/ros/environment`
holds the variables that `/opt/ros/lyrical/setup.sh` would set, and
`/etc/profile.d/ros.sh` loads them at login. Sourcing `setup.sh` instead
takes about 2.5 s on the BBB because it runs Python. A systemd service
that runs a node can load the same file. Services have no `HOME`, so also
give ROS a log directory, or the node aborts with "Failed to get logging
directory":

```ini
[Service]
EnvironmentFile=/etc/ros/environment
Environment=ROS_LOG_DIR=/var/log/ros
LogsDirectory=ros
ExecStart=/opt/ros/lyrical/lib/demo_nodes_cpp/talker
```

A single command over SSH (`ssh root@192.168.7.2 'cmd'`) skips the login
scripts, so it has no ROS environment. Use `host/bbb-ros` from your PC
instead. It loads the environment, then runs the command:

```bash
host/bbb-ros ros2 node list
host/bbb-ros ros2 topic echo /chatter   # Ctrl-C stops it on the board too
host/bbb-ros                            # plain interactive login
```

Set `BBB_HOST` to target another board (default `root@192.168.7.2`) and
`BBB_SSH_OPTS` for extra ssh options. On images without
`/etc/ros/environment`, it sources `setup.sh` instead.

## USB networking

The mini-USB port acts as a USB network adapter (CDC-NCM, `g_ncm`). The
board is `192.168.7.2`. Its DHCP server gives your PC `192.168.7.1`, with
no gateway or DNS, so your PC's internet traffic doesn't go through the
board. On the PC the interface is always `enx020000bbb001`.

```bash
ssh root@192.168.7.2
```

To check the link, run `networkctl` on the board; `usb0` should be
`configured`. On the PC, `ip addr show enx020000bbb001` should show
`192.168.7.1` marked `dynamic`.

If NetworkManager doesn't pick up the address automatically, add a static
profile once:

```bash
sudo nmcli con add type ethernet ifname enx020000bbb001 con-name bbb-usb \
    ipv4.method manual ipv4.addresses 192.168.7.1/24 ipv6.method link-local
```

Remove it with `sudo nmcli connection delete bbb-usb` if it's no longer
needed; NetworkManager then falls back to DHCP from the board.

The setup comes from `meta-bbb-ros/recipes-connectivity/bbb-usb-net/`.

## ROS 2 on your PC

The `ros2` CLI is slow on the BBB (`ros2 --help` takes about 13 s), so
it's handier to run it on your PC and reach the board's nodes over the
network. ROS 2 isn't on PyPI, so `pip`/`uv` can't install it.
`host/install-ros2` installs Lyrical from the official ROS apt
repository:

```bash
host/install-ros2             # ros-lyrical-ros-base: CLI and core libraries
host/install-ros2 --desktop   # ros-lyrical-desktop: adds RViz, rqt and demos
```

It checks that packages.ros.org supports your Ubuntu release, enables
`universe`, installs the `ros2-apt-source` package (which adds the
repository and its signing key), then installs the ROS packages. It also
installs `example-interfaces`, because the board's demo nodes publish its
message types and `ros-base` doesn't include it; without it,
`ros2 topic echo /chatter` reports "The message type
'example_interfaces/msg/String' is invalid". It uses `sudo` for apt and is
safe to rerun.

Then load ROS in each shell, or add the line to `~/.bashrc`:

```bash
source /opt/ros/lyrical/setup.bash
```

To check that the PC sees the board, start a talker on the board and
listen on the PC:

```bash
host/bbb-ros /opt/ros/lyrical/lib/demo_nodes_cpp/talker &
sleep 5
ros2 topic echo /chatter
```

Discovery takes a few seconds. Without the wait, `ros2 topic echo` exits
with "does not appear to be published yet … Could not determine the type",
and `ros2 node list` can come back empty; run them again. If nothing
arrives, check for a firewall blocking UDP on
`enx020000bbb001` (`sudo ufw status`) and that `ROS_DOMAIN_ID` is the same
on both sides (unset means 0).

## Using the SDK

```bash
./poky-glibc-x86_64-bbb-ros-image-*-toolchain-*.sh -d ~/sdk/bbb-ros
source ~/sdk/bbb-ros/environment-setup-cortexa8hf-neon-poky-linux-gnueabi
cd ~/my_ws && colcon build
```

The SDK includes colcon, ament, rclcpp and the rosidl generators. Python
nodes need no cross-compilation.

To run a cross-compiled node, copy it to the board and run it with the
ROS environment loaded, which puts the ROS libraries on the library path.
For a package `hello` with an executable `talker`:

```bash
scp install/lib/hello/talker root@192.168.7.2:/tmp/
host/bbb-ros /tmp/talker
```

## Tests

The tests use Yocto's own test framework (oeqa) and live in
`meta-bbb-ros/lib/oeqa/`. They cover the meta-ros bugs this layer works
around, and are written so they could move into meta-ros.

```bash
./build.sh sdk          # build the SDK first; test-sdk tests the built one
./build.sh test-sdk     # SDK tests (bitbake -c testsdk)
./build.sh selftest     # build-system tests (oe-selftest)
./build.sh test-board   # runtime tests on the board (bitbake -c testimage)
```

**SDK tests** (`sdk/cases/ros_sdk.py`): `test-sdk` installs the SDK in a
temporary directory and checks that:

- sourcing it sets up ROS (`ROS_DISTRO`, and `AMENT_PREFIX_PATH`
  pointing into the SDK's target sysroot)
- plain `cmake` finds `ament_cmake`
- a minimal `rclcpp` node builds with colcon and with plain `cmake`, and
  the result is an ELF for the target
- a pure-Python (`ament_python`) package builds with colcon
- an interface package (a message with fixed-size `float64`, `int64` and
  `int32` arrays) builds with colcon, CMake used the target's Python and
  NumPy headers, and the generated modules are target ELFs

Each test skips if the SDK lacks the packages it needs. Without colcon,
CMake needs `CMAKE_PREFIX_PATH="$AMENT_PREFIX_PATH"`: colcon sets that
itself, and on Ubuntu plain `cmake` finds ROS through `PATH`, which the SDK
leaves out.

Interface packages also need
`--cmake-args -DPython3_NumPy_INCLUDE_DIR=$OECORE_TARGET_SYSROOT/usr/lib/python3.14/site-packages/numpy/_core/include`.
CMake finds NumPy by importing it with the SDK's x86-64 `python3`, but the
SDK puts the target's ARM NumPy first on `PYTHONPATH`, so the import fails
and CMake reports NumPy missing. (`ros-sdk-env` exports
`PYTHON3_NUMPY_INCLUDE_DIR`, but CMake doesn't read it, and it names
`numpy/core`, which NumPy 2 renamed to `numpy/_core`.)
`test_sdk_still_needs_numpy_hint` is a canary: when it fails, the SDK
finds NumPy by itself and the hint can go.

Only these ROS tests run by default (`TESTSDK_SUITES` in
`kas/bbb-ros2.yml`).

**Build-system tests** (`selftest/cases/ros_cross_python.py`): configure
`unique-identifier-msgs` and read its `CMakeCache.txt` to check which
Python and NumPy headers CMake chose ([meta-ros#1205](https://github.com/ros/meta-ros/issues/1205)).
Checking the paths, rather than only that the build succeeds, also catches
NumPy, which has no equivalent of Python's `LONG_BIT` check and builds
silently with the wrong type sizes.

- `test_target_python_headers`: with `ros-cross-python`, both are the
  target's.
- `test_upstream_still_needs_workaround`: without it, both are still the
  native ones. When this fails, meta-ros has fixed #1205; drop the class
  and this test.

**Runtime tests** (`runtime/cases/ros_runtime.py`): run over SSH on the
board (`kas/test-board.yml` sets `TEST_TARGET = "simpleremote"`), or on
QEMU with a QEMU `MACHINE`. The board must be running the current image on
the USB link. They check that:

- `rclpy` imports
- a Python node hears the C++ `demo_nodes_cpp` talker, and the C++
  listener hears the Python `demo_nodes_py` talker
- messages with NumPy array fields (`sensor_msgs/Imu`,
  `unique_identifier_msgs/UUID`) survive a serialize/deserialize round
  trip through their C extensions

Message modules built against another architecture's NumPy headers
(#1205) build cleanly but break at runtime. Built that way in the SDK, the
`int64` fields of the interface fixture above abort on the board with
"Assertion `PyArray_TYPE(seq_field) == NPY_INT64' failed";
`files/ros/numpy_roundtrip.py numbers` runs that check. None of the image's
own messages have fixed-size 64-bit integer arrays, the type whose NumPy
type code differs between x86-64 (`long`) and 32-bit ARM (`long long`), so
the round trip on them is a smoke test rather than proof of correct
headers.

`oe-selftest` builds in a temporary `build-st/` (removed if the tests pass)
and refuses to run with `rm_work` enabled, so `./build.sh selftest` adds
the `kas/selftest.yml` overlay, which turns `rm_work` off for that run.

### Mutation testing

Passing tests show the build works; they don't show the tests would notice
if it broke. `tools/mutate` checks that. Each mutant in
`mutants/config.yml` is a deliberate break in the build configuration,
such as a package removed from the SDK or the `ros-cross-python` class
disabled. The runner applies one mutant at a time as a kas overlay
(through `KAS_OVERLAY` in `build.sh`), rebuilds what it affects, runs the
tests it names, and reports:

| Outcome | Meaning |
| --- | --- |
| killed | A test failed: the tests catch this break |
| survived | Every test passed: a missing test, unless the mutant marks it as a known gap (`expect: null`) |
| equivalent | The SDK came out identical, so the mutant changed nothing |
| build-broken | The build failed before any test ran |

Each mutant names the test expected to catch it, and the report flags any
that were caught by something else or missed.

```bash
tools/mutate --list                    # the mutants
tools/mutate                           # all of them: baseline, then each mutant
tools/mutate --only no-ros-cross-python
```

The unmutated tests run first and must pass. Logs and `report.md` go to
`build/mutate/`. Each SDK mutant rebuilds the SDK (mostly from sstate), and
the run ends by restoring the unmutated SDK. Runtime tests aren't included,
because `test-board` tests whatever is flashed on the board, not the
mutant's image.

To close a gap the report shows, write a test that fails with the mutant
and passes without it, then rerun that mutant.

The first run's results and findings are in
[docs/mutation-testing-pilot.md](docs/mutation-testing-pilot.md).

## Notes

- The BBB has 512 MB of RAM. `ros-core` plus a few C++ nodes fit, but keep
  Python and launch-heavy setups small.
- 32-bit ARM is a Tier 3 platform for ROS 2 upstream. meta-ros builds it,
  but upstream doesn't CI-test it.
- meta-ros compiles target ROS packages against the build host's Python
  headers, which breaks 32-bit targets like the BBB. The
  `ros-cross-python` class in `meta-bbb-ros/classes/` points CMake at the
  target's Python and NumPy headers instead. Tracked upstream in
  [ros/meta-ros#1205](https://github.com/ros/meta-ros/issues/1205); drop the
  class once it's fixed. The tests under [Tests](#tests), proposed as a
  start on an upstream SDK test suite, are described in a
  [comment](https://github.com/ros/meta-ros/issues/1205#issuecomment-7322615622)
  on that issue.
- Lyrical's `ros-sdk.inc` in meta-ros is missing packages the SDK needs
  (`nativesdk-ros-sdk-env`, `ament-cmake-ros-core` and others), so
  `bbb-ros-image.bb` appends them itself. Reported upstream as
  [ros/meta-ros#1920](https://github.com/ros/meta-ros/issues/1920); drop the
  workaround once it's fixed. The NumPy and `CMAKE_PREFIX_PATH` hints
  described under [Tests](#tests) are reported in a
  [follow-up comment](https://github.com/ros/meta-ros/issues/1920#issuecomment-7325989283)
  on the same issue.

## License

MIT. See [LICENSE](LICENSE). The layers this build fetches (bitbake,
openembedded-core, meta-yocto, meta-openembedded, meta-ros) and the packages
they build keep their own licenses.
