from setuptools import setup

package_name = "ros_sdk_py"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="meta-bbb-ros",
    maintainer_email="nobody@example.com",
    description="Minimal rclpy publisher used by the ROS SDK tests",
    license="MIT",
    entry_points={"console_scripts": ["talker = ros_sdk_py.talker:main"]},
)
