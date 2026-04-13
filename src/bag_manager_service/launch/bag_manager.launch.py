import os
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration


def generate_launch_description():
    """Generate launch description for bag manager system"""
    
    # Declare arguments
    bag_storage_path = DeclareLaunchArgument(
        'bag_storage_path',
        default_value=os.path.expanduser('~/ros2_bags'),
        description='Path to store bag files'
    )
    
    topics_to_record = DeclareLaunchArgument(
        'topics_to_record',
        default_value=['/camera/image/compressed', '/kc1400/heading'],
        description='Topics to record'
    )
    
    # ROS2 Bag Manager Node
    bag_manager_node = Node(
        package='bag_manager_service',
        executable='bag_manager_node',
        name='bag_manager',
        parameters=[
            {'bag_storage_path': LaunchConfiguration('bag_storage_path')},
            {'topics_to_record': LaunchConfiguration('topics_to_record')},
        ],
        output='screen'
    )
    
    return LaunchDescription([
        bag_storage_path,
        topics_to_record,
        bag_manager_node,
    ])
