from setuptools import setup

package_name = 'bag_manager_service'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    author='JetSeaAI',
    author_email='jetseaai@example.com',
    maintainer='JetSeaAI',
    maintainer_email='jetseaai@example.com',
    keywords=['ROS', 'ROS2', 'bag', 'manager'],
    classifiers=[
        'Intended Audience :: Developers',
        'License :: OSI Approved :: Apache Software License',
        'Programming Language :: Python',
        'Programming Language :: Python :: 3',
        'Programming Language :: Python :: 3.8',
        'Programming Language :: Python :: 3.9',
        'Programming Language :: Python :: 3.10',
    ],
    entry_points={
        'console_scripts': [
            'bag_manager_node = bag_manager_service.bag_manager_node:main',
        ],
    },
)
