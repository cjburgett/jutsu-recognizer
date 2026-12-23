import argparse
import csv
import os

import cv2
import numpy as np
from rclpy.serialization import deserialize_message
import rosbag2_py
from rosidl_runtime_py.utilities import get_message


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description='Extract labeled frames from a ROS2 MCAP bag.'
    )
    parser.add_argument('--bag', required=True, help='Path to the MCAP bag file')
    parser.add_argument('--labels', required=True, help='Path to the labels csv file')
    parser.add_argument('--out', required=True, help='Path to the output directory')
    parser.add_argument('--every-n', type=int, default=1, help='Extract every n frames')
    return parser.parse_args(argv)


def load_labels(labels_path):
    labels = []
    with open(labels_path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            label_tuple = (int(row['start_ns']), int(row['end_ns']), row['label'])
            labels.append(label_tuple)
    return labels


# assign the label to the frame based on the timestamp
def assign_labels(stamp_ns, intervals):
    for interval in intervals:
        if stamp_ns >= interval[0] and stamp_ns <= interval[1]:
            return interval[2]
    return None


def extract_frames(bag_path, intervals, output_dir, every_n):
    count_frames = 0
    rows = []
    norm_bag = os.path.normpath(bag_path)
    session = os.path.basename(norm_bag)
    if session == 'bag':
        session = os.path.basename(os.path.dirname(norm_bag))
    image_topic = '/image_raw/compressed'

    reader = rosbag2_py.SequentialReader()
    storage_options = rosbag2_py.StorageOptions(uri=str(bag_path), storage_id='mcap')
    converter_options = rosbag2_py.ConverterOptions(
        input_serialization_format='',
        output_serialization_format='',
    )
    reader.open(storage_options, converter_options)

    topic_types = {t.name: t.type for t in reader.get_all_topics_and_types()}
    msg_type = get_message(topic_types[image_topic])

    while reader.has_next():
        topic, data, _ = reader.read_next()
        if topic != image_topic:
            continue

        msg = deserialize_message(data, msg_type)
        stamp_ns = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec
        label = assign_labels(stamp_ns, intervals)
        if label is None:
            continue

        keep = (count_frames % every_n == 0)
        count_frames += 1
        if not keep:
            continue

        buf = np.frombuffer(msg.data, dtype=np.uint8)
        img = cv2.imdecode(buf, cv2.IMREAD_COLOR)
        if img is None:
            continue

        label_dir = os.path.join(output_dir, label)
        os.makedirs(label_dir, exist_ok=True)
        frame_path = os.path.join(label_dir, f'{stamp_ns}.jpg')
        cv2.imwrite(frame_path, img)
        rows.append([frame_path, stamp_ns, label, session])

    return rows


def write_index(output_dir, rows):
    os.makedirs(output_dir, exist_ok=True)
    index_path = os.path.join(output_dir, 'index.csv')
    with open(index_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['path', 'stamp_ns', 'label', 'session'])
        writer.writerows(rows)


def main(argv=None):
    args = parse_args(argv)
    intervals = load_labels(args.labels)
    rows = extract_frames(args.bag, intervals, args.out, args.every_n)
    write_index(args.out, rows)
    print(f'Extracted {len(rows)} frames to {args.out}')


if __name__ == '__main__':
    main()
