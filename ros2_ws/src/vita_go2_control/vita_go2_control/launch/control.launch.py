#!/usr/bin/env python3
from launch import LaunchDescription
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        Node(
            package='vita_go2_control',
            executable='vita_go2_control',
            name='vita_go2_control',
            output='screen',
            parameters=[
                {'server': '10.1.101.37'},
                {'port': 8081},
            ]
        )
    ])
