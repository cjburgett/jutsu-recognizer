# `jutsu_eval`

Dataset recording and evaluation tools for Jutsu Recognizer.

## Data directory layout

Recorded bags and label files live **outside git** under `~/jutsu_data/`:

```text
~/jutsu_data/
├── session1/           # Normal lighting & clothes (used to teach / train)
│   ├── labels.csv      # start_ns,end_ns,label (ROS clock timestamps)
│   └── bag/
│       ├── bag_0.mcap
│       └── metadata.yaml
└── session2/           # Different shirt & lighting (held-out eval)
    ├── labels.csv
    └── bag/
        ├── bag_0.mcap
        └── metadata.yaml
```

### `labels.csv` format

```csv
start_ns,end_ns,label
1798046433615620863,1798046438715620863,dog
...
```

- `start_ns` / `end_ns`: ROS clock timestamps in nanoseconds (same time base as `/image_raw/compressed` message header stamps).
- `label`: one of `dog`, `fist_bump`, `prayer`, `snake`, `horse`, or `none` (random motion and empty frame). Countdown and rest phases are not written to the CSV.

## Recording a session

Source the workspace in each terminal:

```bash
source /opt/ros/jazzy/setup.bash
source ~/Documents/Robotics_Demos/jutsu_ws/install/setup.bash
```

1. **Camera**
   ```bash
   ros2 launch jutsu_bringup camera.launch.py
   ```
2. **Live preview** (optional — select `/image_raw`, not `/image_raw/compressed`)
   ```bash
   ros2 run rqt_image_view rqt_image_view
   ```
3. **Coach + label writer** (use `session:=session2` for the second session)
   ```bash
   ros2 run jutsu_eval record_session --ros-args -p session:=session1
   ```
4. **Bag recorder** (start right after the coach)
   ```bash
   mkdir -p ~/jutsu_data/session1
   ros2 bag record -s mcap -o ~/jutsu_data/session1/bag --topics /image_raw/compressed /session_prompt
   ```

When `record_session` logs `Session complete`, stop the bag (`Ctrl+C`), then the coach.

### Verifying a recording

```bash
ros2 bag info ~/jutsu_data/session1/bag
wc -l ~/jutsu_data/session1/labels.csv
```

Expect ~25–30 Hz on `/image_raw/compressed` and 18 lines in `labels.csv` (header + 5 signs × 3 reps + 2 `none` windows).
