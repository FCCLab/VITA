from setuptools import find_packages, setup

package_name = 'vita_go2_control'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/launch', ['vita_go2_control/launch/control.launch.py']),
    ],
    install_requires=['setuptools'],
    zip_safe=False,
    maintainer='unitree',
    maintainer_email='unitree@example.com',
    description='TODO: Package description',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'vita_go2_control = vita_go2_control.control_node:main',
        ],
    },
)
