"""
Timed sign-recording coach + automatic label writer for dataset capture.

Why this exists
---------------
We need labeled webcam frames for training/eval *before* any ML code exists.
Hand-labeling every frame is slow and error-prone. Instead we run a fixed
script (countdown → hold → rest × signs, then random motion and empty frame)
and record *time windows* on the ROS clock. A separate bag process records
the camera. Later we join: if a frame's stamp falls inside a CSV interval,
that frame gets that label.

What this node does *not* do
----------------------------
It never opens the camera or writes images. Images come from v4l2_camera (or
similar) into a bag. This node only publishes human-facing prompts and writes
labels.csv next to the session directory under ~/jutsu_data/<session>/.

How it interacts with collection (typical three terminals)
----------------------------------------------------------
1. Camera launch → publishes /image_raw (and usually /image_raw/compressed).
2. This node → publishes /session_prompt; writes labels.csv with
   start_ns,end_ns,label using the ROS clock (same clock family as message
   stamps, so bag replay and labels stay aligned).
3. ros2 bag record -s mcap /image_raw/compressed /session_prompt
   → stores frames + prompts with timestamps. Session param avoids overwrite
   (e.g. session1 vs session2 for train/held-out).

Why labels use ROS time, not wall-clock time
--------------------------------------------
Bag messages carry ROS header stamps. Matching must use the same time base.
Wall time can drift or disagree if the bag is played later.

Method map
----------
__init__
    Build the phase list, open labels.csv (header row), create the
    /session_prompt publisher, start a ~10 Hz timer. Declare `session` so
    output goes to ~/jutsu_data/<session>/. No sleeping — spin drives work.

on_timer
    Heartbeat. For the current phase: build prompt text, publish/log when it
    changes, check elapsed ROS time vs phase duration. When time is up, call
    finish_phase then advance. Most ticks only re-check the clock.

finish_phase
    Called once when a phase ends. If kind is hold, random, or empty, append
    one CSV row [start_ns, end_ns, label]. Countdown/rest are prompts only
    (no row). random/empty still get rows with label "none" so negative
    examples are explicitly timed, not left as unlabeled gaps.

advance
    Move to the next phase and reset phase_start (and last_prompt). When the
    list is exhausted: close the CSV, cancel the timer, log completion.

main
    rclpy.init → construct node → spin until shutdown → destroy/shutdown.

Constants
---------
SIGNS / DURATIONS / REPS / TOPIC / LABELED_KINDS define the fixed script so
every recording session has the same structure for fair train/test splits.
"""

import csv
from pathlib import Path

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


SIGNS = ('dog', 'fist_bump', 'prayer', 'snake', 'horse')
DURATIONS = {
    'first_countdown': 10,
    'countdown': 3,
    'hold': 5,
    'rest': 2,
    'random': 30,
    'empty': 10,
}
REPS = 3
TOPIC = '/session_prompt'
LABELED_KINDS = ('hold', 'random', 'empty')


class RecordSession(Node):

    def __init__(self):
        super().__init__('record_session')
        self.publisher_ = self.create_publisher(String, TOPIC, 10)

        self.phases = []
        for sign in SIGNS:
            for rep in range(REPS):
                countdown_s = DURATIONS['first_countdown'] if rep == 0 else DURATIONS['countdown']
                self.phases.append({'kind': 'countdown', 'label': sign, 'seconds': countdown_s})
                self.phases.append({'kind': 'hold', 'label': sign, 'seconds': DURATIONS['hold']})
                self.phases.append({'kind': 'rest', 'label': sign, 'seconds': DURATIONS['rest']})
        self.phases.append({'kind': 'random', 'label': 'none', 'seconds': DURATIONS['random']})
        self.phases.append({'kind': 'empty', 'label': 'none', 'seconds': DURATIONS['empty']})

        self.index = 0
        self.phase_start = self.get_clock().now()
        self.last_prompt = None

        self.declare_parameter('session', 'session1')
        session = self.get_parameter('session').value
        session_dir = Path.home() / 'jutsu_data' / session
        session_dir.mkdir(parents=True, exist_ok=True)
        self.csv_file = open(session_dir / 'labels.csv', 'w', newline='')
        self.csv_writer = csv.writer(self.csv_file)
        self.csv_writer.writerow(['start_ns', 'end_ns', 'label'])

        self.timer = self.create_timer(0.1, self.on_timer)

    def on_timer(self):
        phase = self.phases[self.index]

        if phase['kind'] == 'countdown':
            prompt = f"Hold {phase['label']} in {phase['seconds']}s"
        elif phase['kind'] == 'hold':
            prompt = f"HOLD {phase['label']}"
        elif phase['kind'] == 'rest':
            prompt = 'rest'
        elif phase['kind'] == 'random':
            prompt = 'random motion'
        elif phase['kind'] == 'empty':
            prompt = 'empty frame, hands out'
        else:
            raise ValueError(f"Invalid phase kind: {phase['kind']}")

        if prompt != self.last_prompt:
            self.last_prompt = prompt
            self.get_logger().info(prompt)
            msg = String()
            msg.data = prompt
            self.publisher_.publish(msg)

        elapsed_ns = (self.get_clock().now() - self.phase_start).nanoseconds
        if elapsed_ns >= phase['seconds'] * 1_000_000_000:
            self.finish_phase(phase)
            self.advance()

    def finish_phase(self, phase):
        if phase['kind'] not in LABELED_KINDS:
            return
        start_ns = self.phase_start.nanoseconds
        end_ns = self.get_clock().now().nanoseconds
        self.csv_writer.writerow([start_ns, end_ns, phase['label']])

    def advance(self):
        self.index += 1
        if self.index >= len(self.phases):
            self.csv_file.close()
            self.get_logger().info('Session complete')
            self.timer.cancel()
            return
        self.phase_start = self.get_clock().now()
        self.last_prompt = None


def main(args=None):
    rclpy.init(args=args)
    node = RecordSession()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()
