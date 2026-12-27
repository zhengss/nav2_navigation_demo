from setuptools import setup

setup(
    name='nav2_demo',
    version='0.1.0',
    packages=['nav2_demo'],
    data_files=[
        ('share/ament_index/resource_index/packages',
         ['resource/nav2_demo']),
        ('share/nav2_demo', ['package.xml']),
        ('share/nav2_demo/launch', [
            'launch/spawn_robot.launch.py',
            'launch/slam.launch.py',
            'launch/localization.launch.py',
            'launch/navigation.launch.py',
        ]),
        ('share/nav2_demo/config', [
            'config/nav2_params.yaml',
            'config/slam_toolbox.yaml',
            'config/nav2_default_view.rviz',
        ]),
        ('share/nav2_demo/worlds', ['worlds/room.world']),
        ('share/nav2_demo/urdf', ['urdf/diff_robot.urdf.xacro']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='Learner',
    maintainer_email='demo@example.com',
    description='Nav2 自主导航实战项目',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'cmd_vel_safety = nav2_demo.cmd_vel_safety:main',
        ],
    },
)
