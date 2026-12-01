SUMMARY = "ROS 2 environment for login shells and systemd services"
DESCRIPTION = "Installs /etc/ros/environment, the fixed result of sourcing \
the ROS setup.sh, and /etc/profile.d/ros.sh, which loads it into login \
shells. systemd units can use it with EnvironmentFile=."
LICENSE = "MIT"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/MIT;md5=0835ade698e0bcf8506ecda2f7b4f302"

SRC_URI = " \
    file://environment.in \
    file://ros.sh.in \
"

S = "${UNPACKDIR}"

# ros_prefix, ros_bindir, ros_libdir and PYTHON_DIR
inherit ros_opt_prefix

do_install() {
    for f in environment ros.sh; do
        sed -e 's|@ROS_DISTRO@|${ROS_DISTRO}|g' \
            -e 's|@ROS_PYTHON_VERSION@|${ROS_PYTHON_VERSION}|g' \
            -e 's|@ROS_PREFIX@|${ros_prefix}|g' \
            -e 's|@ROS_BINDIR@|${ros_bindir}|g' \
            -e 's|@ROS_LIBDIR@|${ros_libdir}|g' \
            -e 's|@ROS_PYTHONPATH@|${ros_libdir}/${PYTHON_DIR}/site-packages|g' \
            ${S}/$f.in > ${WORKDIR}/$f
    done
    install -D -m 0644 ${WORKDIR}/environment ${D}${sysconfdir}/ros/environment
    install -D -m 0644 ${WORKDIR}/ros.sh ${D}${sysconfdir}/profile.d/ros.sh
}

FILES:${PN} = " \
    ${sysconfdir}/ros/environment \
    ${sysconfdir}/profile.d/ros.sh \
"

RDEPENDS:${PN} = "ros-environment"
