# Jutsu Recognizer

[![CI](https://github.com/cjburgett/jutsu-recognizer/actions/workflows/ci.yml/badge.svg)](https://github.com/cjburgett/jutsu-recognizer/actions/workflows/ci.yml)

A ROS 2 portfolio project that watches a webcam, recognizes Naruto-style hand signs with a few-shot ML model you can teach live, chains signs into jutsus, and drives a simulated robot in Isaac Sim. This repo is a colcon workspace overlay with packages for interfaces, vision, recognition, effects, and bringup.

## Camera mode (S0-3)

Configured in `jutsu_bringup/config/camera.yaml` and started with `jutsu_bringup/launch/camera.launch.py`.

| Setting | Value | Why |
|---------|--------|-----|
| Device | `/dev/video0` | USB webcam capture node (`v4l2-ctl --list-devices`) |
| Format | `YUYV` | What `v4l2_camera` supports well (MJPG often isn’t) |
| Size | `640×480` | On this webcam, YUYV @ 1280×720 is only ~10 fps; 640×480 does **30 fps** |
| Output | `yuv422_yuy2` | No CPU convert from YUYV (rgb8 was capping ~19 Hz); CV can convert later |
| QoS | best effort, depth 1 | Sensor stream — drop old frames instead of blocking |

The camera hardware can do **MJPG 1280×720 @ 30 fps**, but with the stock `v4l2_camera` driver we use YUYV 640×480 + `yuv422_yuy2` so `/image_raw` can hit ~28–30 Hz.

### Bring up the camera

From the workspace (`jutsu_ws`), after building and sourcing:

```bash
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 launch jutsu_bringup camera.launch.py
```

In another terminal:

```bash
ros2 topic hz /image_raw
ros2 run rqt_image_view rqt_image_view
```
