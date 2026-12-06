# Jutsu Recognizer — ROS 2 + ML Design Doc

Nov 7, 2026 · @chris

## Overview and goals

A ROS 2 system that watches a webcam, recognizes Naruto hand signs with a few-shot ML model you can teach live, chains signs into jutsus, and makes a simulated robot in Isaac Sim act on each jutsu. Target effort: about three weekends, roughly 25–30 hours.

The point is a portfolio piece that shows, end to end: sensor bringup, a GPU ML node, custom interfaces, a stateful C++ node, launch and config, tests, and measured results.

### Goals

- Recognize 6 hand signs live from a webcam, taught with about 20 frames each
- Detect 3 jutsus (sign sequences) and trigger a visible effect
- Add a new sign at runtime through a ROS 2 service, with no retraining
- Drive a simulated robot in Isaac Sim through a ROS 2 action per jutsu
- Run the whole stack from Docker with one command
- Report accuracy, latency and false-trigger rate from recorded rosbags
- Ship a README with an architecture diagram, results and a 60–90 s demo video

### Non-goals (for v1)

- Training a detector from scratch or using all 12 canon signs
- The ESP32-CAM: dropped, because it lowers image quality and adds Wi-Fi latency without adding interview value
- micro-ROS and physical effects (stretch goals)
- Running on an embedded device; everything runs on your desktop GPU

## Hardware

Use your 1080p USB webcam as the only camera. It gives a steady 30 fps, low and predictable USB latency, and plug-and-play support in ROS 2 through `v4l2_camera`. The ESP32-CAM is out of scope: at roughly 10–15 fps over Wi-Fi, it would add noise and latency without making the project stronger in interviews.

| Item | Role | Need | Approx. cost |
|------|------|------|--------------|
| Desktop PC (RTX 5070 Ti, 32 GB, Linux) | Runs all nodes, the GPU model and Isaac Sim | Required (have) | — |
| USB webcam, 1080p UVC | Main camera | Required (have) | — |
| Desk lamp or small ring light | Even lighting on your hands | Strongly recommended | $15–30 |
| Plain backdrop (wall, sheet) | Cuts background clutter in embeddings | Recommended | $0 |
| Small tripod or monitor clamp | Fixed camera position between teach and test | Recommended | $10–20 |
| ESP32 + WS2812 LED strip | Physical jutsu effect via micro-ROS | Stretch | $15–25 |

Costs are rough estimates. Confirm the webcam shows up with `v4l2-ctl --list-devices`. RTX 50-series GPUs need Isaac Sim 5.x; older releases lack Blackwell support.

## Software stack

Stay on the ROS 2 distro you already have installed. If that's Jazzy on Ubuntu 24.04, keep it: it's an LTS release, and it's the safer choice if Isaac Sim comes in later.

| Layer | Choice | Notes |
|-------|--------|-------|
| Camera driver | `v4l2_camera` (or `usb_cam`) | Publishes `sensor_msgs/Image` + `CameraInfo` |
| Image plumbing | `cv_bridge`, `image_transport` | compressed transport for rosbags |
| Vision node | Python, `rclpy` | ML ecosystem lives in Python |
| Embedding model | DINOv2 ViT-S/14 via `torch.hub`, PyTorch + CUDA | 384-dim features, fp16 on GPU |
| Hand localization | Fixed ROI first, then MediaPipe Hands | MediaPipe also feeds the landmark baseline |
| Baseline classifier | scikit-learn (logistic regression on landmarks) | For the comparison in Evaluation |
| Recognizer node | C++, `rclcpp` | Pure logic; shows C++ and fits a C++ sprint |
| Simulator | Isaac Sim 5.1 + `isaacsim.ros2.bridge` | Jazzy recommended on Ubuntu 24.04 |
| Robot control | ROS 2 actions (`rclcpp_action` or `rclpy.action`) | Goal, feedback and cancel per jutsu |
| Containers | Docker + Compose, NVIDIA Container Toolkit | GPU, webcam and display passed in |
| Tests | gtest, pytest, `launch_testing` | Run by `colcon test` |
| Tooling | rosbag2, rqt_image_view, RViz, Foxglove (optional) | Recording, debugging, demo capture |
| CI | GitHub Actions + `ros-tooling/setup-ros` | Build + test on every push |

**Python environment:** Until Stage 7, use a venv created with `--system-site-packages` so `rclpy` stays visible, and source ROS before activating it. Stage 7's Docker image then pins the whole environment.

Isaac Sim ships its own Python 3.11, so run it as a separate process and talk to it only over ROS 2 topics and actions. Don't import it into your nodes.

## System architecture

Four nodes in a straight pipeline: camera, classifier, recognizer, effects. Each hop is a typed topic, so any stage can be replaced, replayed from a bag, or tested alone.

```
v4l2_camera  --/image_raw-->  sign_classifier  --/hand_sign-->  jutsu_recognizer
                    |                                                    |
                    v                                                    v
            /sign_classifier/debug_image                           /jutsu_progress
                    |                                                    |
                    +---------------------->  jutsu_effects  <-----------+
                                                    ^
                                                    |
                                                 /jutsu
```

Solid boxes are ROS 2 nodes; the classifier is the only node that touches the GPU.

## Interfaces (`jutsu_interfaces`)

### Messages

```text
# HandSign.msg
std_msgs/Header header  # stamp copied from the source camera frame
string label            # "tiger", "ram", ..., or "none"
float32 confidence
string[] top_labels     # top 3, for debugging
float32[] top_scores
```

```text
# Jutsu.msg
std_msgs/Header header
string name
string[] sequence
float32 duration_sec
```

```text
# JutsuProgress.msg
std_msgs/Header header
string[] buffer
string[] candidates
float32 seconds_since_last_sign
```

### Services

```text
# LearnSign.srv
string name
int32 num_frames
---
bool success
int32 total_examples
string message
```

```text
# ForgetSign.srv
string name
---
bool success
string message
```

```text
# ListSigns.srv
---
string[] names
int32[] counts
```

### Topics and QoS

| Topic | Type | From → to | QoS |
|-------|------|-----------|-----|
| `/image_raw` | `sensor_msgs/Image` | v4l2_camera → sign_classifier | Sensor data (best effort, depth 1) |
| `/sign_classifier/debug_image` | `sensor_msgs/Image` | sign_classifier → jutsu_effects | Sensor data |
| `/hand_sign` | `HandSign` | sign_classifier → jutsu_recognizer | Reliable, depth 10 |
| `/jutsu_progress` | `JutsuProgress` | jutsu_recognizer → jutsu_effects | Reliable, depth 10 |
| `/jutsu` | `Jutsu` | jutsu_recognizer → jutsu_effects, jutsu_commander | Reliable, depth 10 |

**sign_classifier parameters:** `backend` (`dino_knn` or `landmark_lr`), `k`, `temperature`, `min_confidence`, `smoothing_frames`, `roi` (x, y, size), `prototype_path`.

### Simulation layer (Stage 6, package `jutsu_sim`)

Two nodes are added below the pipeline. `jutsu_commander` subscribes to `/jutsu` and sends a `PerformJutsu` action goal. `jutsu_motion_server` executes each jutsu as a scripted, closed-loop motion: it publishes `/cmd_vel` and checks progress against `/odom` from Isaac Sim. Isaac Sim runs as its own process with the ROS 2 bridge enabled and owns the robot, its odometry and a sim camera.

```text
# PerformJutsu.action
string name           # "fireball", "shadow_clone", "chidori"
---
bool success
string message
---
string phase          # e.g. "spin", "charge", "return"
float32 progress      # 0.0 to 1.0
```

A new jutsu arriving while one is running preempts it (cancel, then send the new goal). The motion for each jutsu lives in YAML next to `jutsus.yaml`, so behavior can change without a rebuild. The overlay shows the action's feedback, so the demo video shows sign → jutsu → robot motion in one frame.

## ML approach

Use frozen DINOv2 embeddings plus nearest-neighbor matching against a prototype bank you fill live. There's no training loop, and a new sign takes about 2 seconds of frames.

1. **Crop the hands.** v1 uses a fixed square ROI in the middle of the frame, drawn on the debug image ("make signs inside the box"). This sidesteps the interlocked-finger failures of hand detectors. v2 replaces it with the union box of MediaPipe's two-hand detections, padded 20%, falling back to the fixed ROI when detection fails.
2. **Embed.** Resize the crop to 224×224, run DINOv2 ViT-S/14 in fp16, take the CLS token (384-dim) and L2-normalize it.
3. **Match.** Compute cosine similarity against every stored example and take a k-NN vote (k = 5). Confidence = the winning class's share of a softmax over per-class max similarity, with temperature as a parameter.
4. **Smooth.** Average class probabilities over the last 3–5 frames before publishing, so single-frame flickers never reach the recognizer.
5. **Reject.** Teach a `none` class from frames of random hand movement and empty frames. Publish `none` when confidence is below `min_confidence`.

**Prototype bank:** Store every example embedding with its label, not just a per-class mean. That keeps k-NN and the shots experiment possible. Save to `prototypes.npz` on every change and load at startup.

**Teaching flow:** Calling `/learn_sign` with `name=tiger`, `num_frames=20` starts a 1-second countdown on the overlay, then captures 20 crops over about 2 seconds. Move your hands slightly while it captures, so the examples vary.

**Baseline for comparison:** MediaPipe's 2×21 hand landmarks, normalized to wrist position and hand scale, fed to logistic regression trained on the same examples. It's expected to lose on interlocked signs, and that result is worth showing.

**If accuracy plateaus:** First add more shots and pick visually distinct signs. Then train a linear probe on the frozen features. Fine-tuning the backbone is out of scope.

## Jutsu recognition

The C++ `jutsu_recognizer` node turns the noisy per-frame `/hand_sign` stream into confirmed signs, matches them against jutsus defined in YAML, and publishes `/jutsu` when a sequence completes.

Config (`jutsu_bringup/config/jutsus.yaml`):

```yaml
jutsu_recognizer:
  ros__parameters:
    sign_hold_frames: 5    # frames in a row to lock in a sign
    min_confidence: 0.7
    max_gap_sec: 1.5       # reset if no new sign in this window
    cooldown_sec: 1.0      # ignore input right after a jutsu fires
    jutsus:
      names: [fireball, shadow_clone, chidori]
      fireball: [snake, ram, boar, horse, tiger]
      shadow_clone: [ram, snake, tiger]
      chidori: [bird, boar, horse]
```

The sequences are simplified placeholders built from 6 starter signs (tiger, ram, snake, boar, horse, bird). Swap in canon sequences once recognition is solid.

### Rules

- **Debounce:** A sign locks in after `sign_hold_frames` consecutive frames with the same label above `min_confidence`. Any other label or `none` resets the hold count.
- **No double counting:** A locked sign is appended only if it differs from the last one in the buffer. Holding Tiger for 3 s counts once.
- **Prefix match:** After each append, the candidates are the jutsus whose sequence starts with the buffer. An exact match publishes `/jutsu` and clears the buffer.
- **Restart on mismatch:** If no jutsu matches, the buffer restarts as just the newest sign, so a wrong first sign doesn't force you to wait out the timeout.
- **Timeout:** A 10 Hz timer clears the buffer when `max_gap_sec` passes with no new sign.
- **Cooldown:** Input is ignored for `cooldown_sec` after a jutsu fires.
- **Progress:** `/jutsu_progress` publishes the buffer and candidate names after every change, which drives the overlay.

Keep the matching logic in a plain C++ class with no ROS dependency (`JutsuMatcher`), and keep the node a thin wrapper. That makes the logic unit-testable with gtest, without spinning up ROS.

## Stages

Nine stages, each ending in something that runs and can be checked. Weekend 1 covers Stages 0–3: a working sign-to-jutsu pipeline. Weekend 2 covers Stages 4–5: one-command launch and measured results. Weekend 3 covers Stages 6–8: Isaac Sim, Docker and publishing. Each stage becomes an epic or a small set of stories.

| # | Stage | What gets built | Exit criteria | Est. |
|---|-------|-----------------|---------------|------|
| 0 | Workspace and camera bringup | colcon workspace, package skeletons, `jutsu_interfaces` msgs/srvs/action, webcam via `v4l2_camera` | `colcon build` clean; `ros2 topic hz /image_raw` ~30 Hz; image in rqt | 1–2 h |
| 1 | Record the eval dataset | Bags of each of 6 signs + random motion, 2 sessions; labels CSV; frame-extraction script | Two labeled bags; extraction script works | 1–2 h |
| 2 | Sign classifier v1 | `sign_classifier`: fixed ROI, DINOv2, k-NN, prototype bank, learn/forget/list, debug image | Teach 6 signs live; `/hand_sign` correct while holding | 3–4 h |
| 3 | Jutsu recognizer (C++) | `JutsuMatcher` + gtests, recognizer node, YAML config, `/jutsu` + `/jutsu_progress` | gtests pass; fake sign sequence fires `/jutsu` | 2–3 h |
| 4 | Effects and one-command launch | overlay node, bringup launch + params | `ros2 launch jutsu_bringup demo.launch.py`; all 3 jutsus fire live | 2–3 h |
| 5 | Evaluation | Replay session-2 bag vs bank from session 1; landmark baseline; latency logging | Results table + confusion matrix + accuracy-vs-shots in `docs/` | 2–3 h |
| 6 | Isaac Sim robot actions | Isaac Sim scene + `jutsu_sim` (`PerformJutsu`, commander, motion server); motion YAML | Each jutsu moves the sim robot; preempt works; `sim.launch.py` | 6–10 h |
| 7 | Docker | Dockerfile + compose (GPU, `/dev/video0`, X11); CI builds image | `docker compose up` runs Stage 4 demo; CI green | 2–3 h |
| 8 | Polish and publish | README, architecture diagram, demo video, CI tests, launch_testing | Public repo, green badge, GIF, results inline | 2–3 h |

Order matters: Recording the dataset in Stage 1, before writing any ML, keeps the evaluation honest. Publishing comes last so the README and video show the robot. Stages 0–5 are still a complete, publishable project if Isaac Sim takes longer than planned.

## Testing and evaluation

Test the logic without hardware, and evaluate the model on a recording session it never saw.

### Tests (all run under `colcon test` in CI)

- `JutsuMatcher` gtests: happy path for each jutsu, debounce, repeated sign counted once, timeout reset, restart on mismatch, cooldown
- `PrototypeBank` pytests: add, forget, save/load round trip, k-NN on synthetic vectors
- `launch_testing`: start the recognizer, publish a scripted `HandSign` sequence, assert one `/jutsu` arrives with the right name

### Metrics to report (teach from session 1, test on session 2)

| Metric | How it's measured |
|--------|-------------------|
| Per-frame sign accuracy and macro F1 | Labeled frames in session-2 bag vs `/hand_sign` |
| Confusion matrix | Same frames, 7 classes including `none` |
| Accuracy vs shots (1, 5, 20 per sign) | Subsample the bank; DINOv2 k-NN vs landmark baseline |
| Jutsu success rate | 20 live attempts per jutsu |
| False triggers per minute | 5 min of random hand motion, count `/jutsu` |
| Latency p50/p95 per stage | `header.stamp` from camera, carried through to `/hand_sign` and `/jutsu` |
| GPU time per frame | Timed around the embed call |

Carry the camera frame's `header.stamp` through every message. That turns end-to-end latency into a subtraction, and it's the detail robotics reviewers look for.

## Repo layout and deliverables

One repo with packages, one job each.

```text
jutsu_ws/src/jutsu/
  jutsu_interfaces/   ament_cmake   msg/HandSign, Jutsu, JutsuProgress;
                                    srv/LearnSign, ForgetSign, ListSigns;
                                    action/PerformJutsu
  jutsu_vision/       ament_python  sign_classifier, backends/{dino_knn, landmark_lr},
                                    prototype_bank.py
  jutsu_recognizer/   ament_cmake   JutsuMatcher lib, recognizer node, test/ (gtest)
  jutsu_effects/      ament_python  overlay node
  jutsu_sim/          ament_python  jutsu_commander, jutsu_motion_server,
                                    config/motions.yaml, isaac/ (scene notes)
  jutsu_bringup/      ament_cmake   launch/{demo,sim}.launch.py,
                                    config/{jutsus,params}.yaml
  jutsu_eval/         ament_python  extract_frames, evaluate, plot scripts
  docker/             Dockerfile, docker-compose.yml
  docs/               architecture.png, results.md, plots, design.md
  .github/workflows/  ci.yml
```

### Portfolio deliverables

- [ ] README: a GIF at the top, a one-paragraph pitch, the architecture diagram, a quick start, the results table
- [ ] 60–90 s demo video: teach a brand-new sign live, then use it in a jutsu
- [ ] Results: confusion matrix, accuracy-vs-shots plot (DINOv2 vs landmarks), latency table
- [ ] Green CI badge
- [ ] Short write-up (blog or LinkedIn) on the landmark-vs-embedding finding

## Stretch goals and risks

Nothing here starts until Stage 8 ships.

### Stretch stages

1. **MediaPipe auto-crop:** Replace the fixed ROI and measure the accuracy change. Best value per hour.
2. **Physical effect via micro-ROS:** ESP32 subscribes to `/jutsu` and drives an LED strip.
3. **Linear probe:** Train on the frozen features if k-NN accuracy plateaus.
4. **Sim camera loop:** Feed the Isaac Sim robot's camera back into a perception node.

### Risks

| Risk | Mitigation |
|------|------------|
| Similar signs get confused | Start with 6 visually distinct signs; add shots; report confusion matrix honestly |
| Lighting or background changes break matching | Lamp + plain backdrop; teach and test in different sessions and report the gap |
| Isaac Sim learning curve eats the weekend | Stock robot + scripted `/cmd_vel`; Stages 0–5 stand alone |
| Isaac Sim's Python 3.11 clashes with ROS | Run Isaac as a separate process; talk only over topics/actions |
| PyTorch/pip clashes with ROS Python | venv with `--system-site-packages` until Stage 7, then Docker |
| Webcam, GPU or display won't pass into Docker | Test each separately (`nvidia-smi`, `v4l2-ctl`, `xeyes`) before the stack |
| Transition frames register as signs | Debounce + probability smoothing + `none` class |
| Scope creep past three weekends | Stretch list stays closed until Stage 8 is done |
