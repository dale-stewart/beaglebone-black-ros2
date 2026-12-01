SUMMARY = "USB gadget networking (CDC-NCM) on the BeagleBone Black mini-USB port"
DESCRIPTION = "Loads g_ncm at boot and configures the board side as \
192.168.7.2/24 via systemd-networkd, with a one-address DHCP server that \
gives the host 192.168.7.1."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = " \
    file://g_ncm.conf \
    file://g_ncm-load.conf \
    file://50-usb-gadget.network \
"

S = "${UNPACKDIR}"

inherit features_check
REQUIRED_DISTRO_FEATURES = "systemd"

do_install() {
    install -D -m 0644 ${S}/g_ncm.conf ${D}${sysconfdir}/modprobe.d/g_ncm.conf
    install -D -m 0644 ${S}/g_ncm-load.conf ${D}${sysconfdir}/modules-load.d/g_ncm.conf
    install -D -m 0644 ${S}/50-usb-gadget.network ${D}${sysconfdir}/systemd/network/50-usb-gadget.network
}

FILES:${PN} = " \
    ${sysconfdir}/modprobe.d \
    ${sysconfdir}/modules-load.d \
    ${sysconfdir}/systemd/network \
"

RDEPENDS:${PN} = "kernel-module-g-ncm"
PACKAGE_ARCH = "${MACHINE_ARCH}"
