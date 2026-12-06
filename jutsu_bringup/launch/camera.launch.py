import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    config = os.path.join(
        get_package_share_directory('jutsu_bringup'),
        'config',
        'camera.yaml',
    )

    # get_package_share_directory is used by ROS 2 to find the share directory of the package
    # in this case, it is the share directory of the jutsu_bringup package
    # and the config directory within it
    # and the camera.yaml file within the config directory
    # so the config variable is the absolute path to the camera.yaml file
    # which is then passed to the Node as a parameter
    # the Node is a v4l2_camera_node, which is a node that publishes the camera image
    # to the /image_raw topic

    return LaunchDescription([
        Node(
            package='v4l2_camera',
            executable='v4l2_camera_node',
            # Must match the top-level key in camera.yaml (v4l2_camera:)
            name='v4l2_camera',
            parameters=[config],
        )
    ])
