#!/usr/bin/env python3
# 0731_rf2o.launch.py

import os
from pathlib import Path
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'robot_name',
            default_value='DP_03',
            description='Robot namespace (DP_03, DP_08, DP_09)'
        ),
        
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='False',
            description='Use sim time'
        ),
        
        Node(
            package='rf2o_laser_odometry',
            executable='rf2o_laser_odometry_node',
            namespace=LaunchConfiguration('robot_name'),
            output='screen',
            parameters=[{
                'laser_scan_topic': 'scan',
                'odom_topic': 'odom', 
                'publish_tf': True,
                'base_frame_id': [LaunchConfiguration('robot_name'), '/base_footprint'],
                'odom_frame_id': [LaunchConfiguration('robot_name'), '/odom'],
                'init_pose_from_topic': '',
                'freq': 10.0,
                'use_sim_time': LaunchConfiguration('use_sim_time')
            }],
        ),
    ])