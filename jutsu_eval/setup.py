from setuptools import find_packages, setup

package_name = 'jutsu_eval'

setup(
    name=package_name,
    version='0.0.0',
    packages=find_packages(exclude=['test']),
    data_files=[
        ('share/ament_index/resource_index/packages',
            ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='christopher-burgett',
    maintainer_email='christopher.burgett@gmail.com',
    description='TODO: Package description',
    license='Apache-2.0',
    extras_require={
        'test': [
            'pytest',
        ],
    },
    entry_points={
        'console_scripts': [
            'record_session = jutsu_eval.record_session:main',
            'extract_frames = jutsu_eval.extract_frames:main',
        ],
    },
)
