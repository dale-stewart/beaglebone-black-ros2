# BeagleBone Black + ROS 2 Lyrical (Yocto Wrynose + meta-ros)

Yocto 6.0.4 "Wrynose" (LTS), `MACHINE = beaglebone-yocto` (mainline
linux-yocto + U-Boot, armv7 Cortex-A8 NEON hard-float), `poky` distro with
systemd, and ROS 2 Lyrical (LTS) from [meta-ros](https://github.com/ros/meta-ros).
Builds run natively with [kas](https://kas.readthedocs.io/). `build.sh`
installs kas into `.venv/` on first use.

| File | Purpose |
| --- | --- |
| `kas/bbb-ros2.yml` | Pinned layers, machine and local.conf settings |
| `meta-bbb-ros/` | `bbb-ros-image`: `ros-image-core` + SSH + demo nodes, and ROS SDK packages for `populate_sdk` |
| `build.sh` | Wrapper around kas |

## Host setup (Ubuntu 26.04)

Install the [Yocto build host packages](https://docs.yoctoproject.org/wrynose/ref-manual/system-requirements.html#required-packages-for-the-build-host).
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
```

The build directory is `build/`. Downloads and sstate are kept in `cache/`. A first build takes several hours and
100+ GB of disk.

Outputs are written to `build/tmp/deploy/`:
- `images/beaglebone-yocto/bbb-ros-image-lyrical-beaglebone-yocto.rootfs.wic.zst` (+ `.wic.bmap`)
- `sdk/poky-glibc-x86_64-bbb-ros-image-cortexa8hf-neon-beaglebone-yocto-toolchain-*.sh`

## Flash and boot

```bash
sudo bmaptool copy build/tmp/deploy/images/beaglebone-yocto/bbb-ros-image-lyrical-beaglebone-yocto.rootfs.wic.zst /dev/sdX
```

To boot from the SD card, hold the **S2 (boot)** button while applying
power. Otherwise the board boots from eMMC. The serial console is on the
6-pin J1 header at 115200 8N1. Root login has no password (see the `dev`
block in `kas/bbb-ros2.yml`, and remove it before deploying).

```bash
# on the board
source /opt/ros/lyrical/setup.sh
ros2 run demo_nodes_cpp talker
```

## USB networking

The mini-USB port acts as a USB network adapter (CDC-NCM, `g_ncm`). The
board is `192.168.7.2`. Its DHCP server gives your PC `192.168.7.1`, with
no gateway or DNS, so your PC's internet traffic doesn't go through the
board. On the PC the interface is always `enx020000bbb001`.

```bash
ssh root@192.168.7.2
```

If NetworkManager doesn't pick up the address automatically, add a static
profile once:

```bash
sudo nmcli con add type ethernet ifname enx020000bbb001 con-name bbb-usb \
    ipv4.method manual ipv4.addresses 192.168.7.1/24 ipv6.method link-local
```

The setup comes from `meta-bbb-ros/recipes-connectivity/bbb-usb-net/`.

## Using the SDK

```bash
./poky-glibc-x86_64-bbb-ros-image-*-toolchain-*.sh -d ~/sdk/bbb-ros
source ~/sdk/bbb-ros/environment-setup-cortexa8hf-neon-poky-linux-gnueabi
cd ~/my_ws && colcon build
```

The SDK includes colcon, ament, rclcpp and the rosidl generators. Python
nodes need no cross-compilation.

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
  class once it's fixed.
- Lyrical's `ros-sdk.inc` in meta-ros is missing packages the SDK needs
  (`nativesdk-ros-sdk-env`, `ament-cmake-ros-core` and others), so
  `bbb-ros-image.bb` appends them itself. Reported upstream as
  [ros/meta-ros#1920](https://github.com/ros/meta-ros/issues/1920); drop the
  workaround once it's fixed.

## License

MIT. See [LICENSE](LICENSE). The layers this build fetches (bitbake,
openembedded-core, meta-yocto, meta-openembedded, meta-ros) and the packages
they build keep their own licenses.
