from setuptools import find_packages, setup

package_name = "hybrid_vtol_bridge"

setup(
    name=package_name,
    version="0.1.0",
    packages=find_packages(exclude=["test"]),
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/hybrid_vtol_bridge"]),
        ("share/hybrid_vtol_bridge", ["package.xml"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Yunus Kunduz",
    maintainer_email="yunuskunduz05@gmail.com",
    description="Status/telemetry-only ROS 2 bridge for hybrid VTOL navigation, health and cargo monitor.",
    license="Proprietary",
    entry_points={
        "console_scripts": [
            "sensor_health_bridge = hybrid_vtol_bridge.sensor_health_bridge:main",
        ],
    },
)
