# Point CMake's FindPython3 at the *target* Python/NumPy headers when
# cross-compiling ROS 2 ament_cmake packages.
#
# Without this, FindPython3 derives Python3_INCLUDE_DIR from the native
# python3.x-config (recipe-sysroot-native) while correctly picking the target
# libpython. On 64-bit targets the x86_64 headers happen to be compatible, so
# meta-ros CI never notices; on 32-bit ARM (BeagleBone Black) it fails with
#   pyport.h: #error "LONG_BIT definition appears wrong for platform"
# and NumPy's arch-specific _numpyconfig.h would be wrong too.

python __anonymous() {
    if not bb.data.inherits_class('ros_ament_cmake', d):
        return
    if any(bb.data.inherits_class(c, d) for c in ('native', 'nativesdk', 'cross')):
        return
    d.appendVar('EXTRA_OECMAKE',
        ' -DPython3_INCLUDE_DIR=${STAGING_INCDIR}/python${PYTHON_BASEVERSION}'
        ' -DPython3_NumPy_INCLUDE_DIR=${STAGING_LIBDIR}/python${PYTHON_BASEVERSION}/site-packages/numpy/_core/include')
}
