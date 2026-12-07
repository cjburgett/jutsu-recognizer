"""Outline for the recording node. Replace the hello-world body below; do not grow it.

Constants (module level, not inside the class):
- SIGNS: the six starter signs, in a fixed order, so every session matches.
  tiger, ram, snake, boar, horse, bird
  A tuple is enough. Nothing in this node changes the list.
- Durations: countdown 3 s, hold 5 s, rest 2 s, random motion 30 s, empty frame 10 s.
- REPS = 3. Each sign is countdown + hold + rest, repeated REPS times.
- TOPIC = '/session_prompt'. The bag command records this name.

Phases: build one list in __init__, in script order.
- For each sign, REPS times: a countdown phase, a hold phase, a rest phase.
- After all signs: one random-motion phase labeled none, then one empty-frame phase labeled none.
- Each phase needs a kind, a label, and a duration. Countdown and rest are prompts only.
  Hold, random, and empty are the rows that go into labels.csv.

RecordSession(Node):
- __init__: create the publisher, build the phase list, remember index 0 and the ROS time
  the current phase started, open labels.csv under the session directory
  (~/jutsu_data/session1 by default; make the directory a parameter so session 2
  does not overwrite it). Start one timer around 0.1 s. Do not sleep here.
- on_timer: build the prompt text for the current phase, publish it, and log the same text.
  If ROS time says this phase's duration has elapsed, finish the phase and advance.
- finish_phase: if the kind is hold, random, or empty, append start_ns,end_ns,label.
  Both times come from the ROS clock (the clock you saved at phase start, and now).
- advance: move to the next phase and store a new start time. When the list is done,
  close the csv and cancel the timer.

main: rclpy.init, construct the node, spin, destroy, shutdown.
The node writes only the csv. A second terminal records the bag.
"""

import csv
from pathlib import Path

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class RecordSession(Node):

    def __init__(self):
        super().__init__('record_session')
        self.signs = ('tiger', 'ram', 'snake', 'boar', 'horse', 'bird')
        self.durations = {
            'countdown': 3, 'hold': 5, 'rest': 2, 'random': 30, 'empty': 10,
        }
        self.reps = 3
        topic = '/session_prompt'
        self.publisher_ = self.create_publisher(String, topic, 10)

        self.phases = []
        for sign in self.signs:
            for _ in range(self.reps):
                self.phases.append({'kind':'countdown', 'label':sign, 'seconds':self.durations['countdown']})
                self.phases.append({'kind':'hold', 'label':sign, 'seconds':self.durations['hold']})
                self.phases.append({'kind':'rest', 'label':sign, 'seconds':self.durations['rest']})

        self.phases.append({'kind': 'random', 'label': 'none', 'seconds': self.durations['random']})
        self.phases.append({'kind': 'empty', 'label': 'none', 'seconds': self.durations['empty']})
        self.index = 0
        self.phase_start = self.get_clock().now()

        # ros2 run ... --ros-args -p session:=session2
        self.declare_parameter('session', 'session1')
        session = self.get_parameter('session').value
        session_dir = Path.home() / 'jutsu_data' / session
        session_dir.mkdir(parents=True, exist_ok=True)
        self.csv_file = open(session_dir / 'labels.csv', 'w', newline='')
        self.csv_writer = csv.writer(self.csv_file)
        self.csv_writer.writerow(['start_ns', 'end_ns', 'label'])

        self.timer = self.create_timer(0.1, self.on_timer)

    def on_timer(self):
        # Runs about 10 times a second. One tick, one phase. No for-loop.
        # A loop here would replay the whole session every 0.1 s.
        #
        # phase = self.phases[self.index]
        # prompt = text for this kind, for example:
        #   countdown -> "Hold TIGER in 3...2...1"
        #   hold      -> "HOLD tiger"
        #   rest      -> "rest"
        #   random    -> "random motion"
        #   empty     -> "empty frame, hands out"
        # msg = String(); msg.data = prompt
        # self.publisher_.publish(msg)
        # self.get_logger().info(prompt)
        #
        # elapsed_ns = (self.get_clock().now() - self.phase_start).nanoseconds
        # if elapsed_ns >= phase.seconds * 1_000_000_000:
        #     self.finish_phase(phase)
        #     self.advance()
        pass

    def finish_phase(self, phase):
        # Countdown and rest do not get a csv row.
        # Hold, random, and empty do:
        #   start_ns = the ROS time saved when this phase began
        #   end_ns = self.get_clock().now()
        #   write "start_ns,end_ns,label" to labels.csv
        pass

    def advance(self):
        # self.index += 1
        # if self.index is past the end of self.phases:
        #     close the csv
        #     self.timer.cancel()
        #     return
        # self.phase_start = self.get_clock().now()
        pass


def main(args=None):
    rclpy.init(args=args)

    minimal_publisher = RecordSession()

    rclpy.spin(minimal_publisher)

    # Destroy the node explicitly
    # (optional - otherwise it will be done automatically
    # when the garbage collector destroys the node object)
    minimal_publisher.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()