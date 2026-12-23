# Copyright 2026 christopher-burgett
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from jutsu_eval.extract_frames import assign_labels


INTERVALS = [
    (1_000_000_000, 6_000_000_000, 'tiger'),
    (8_000_000_000, 13_000_000_000, 'snake'),
    (15_000_000_000, 20_000_000_000, 'none'),
]


def test_inside_interval():
    assert assign_labels(3_500_000_000, INTERVALS) == 'tiger'
    assert assign_labels(10_000_000_000, INTERVALS) == 'snake'
    assert assign_labels(17_500_000_000, INTERVALS) == 'none'


def test_exact_boundaries():
    assert assign_labels(1_000_000_000, INTERVALS) == 'tiger'
    assert assign_labels(6_000_000_000, INTERVALS) == 'tiger'
    assert assign_labels(8_000_000_000, INTERVALS) == 'snake'
    assert assign_labels(13_000_000_000, INTERVALS) == 'snake'


def test_in_rest_gap():
    assert assign_labels(6_000_000_001, INTERVALS) is None
    assert assign_labels(7_000_000_000, INTERVALS) is None
    assert assign_labels(7_999_999_999, INTERVALS) is None
    assert assign_labels(14_000_000_000, INTERVALS) is None


def test_before_first_and_after_last():
    assert assign_labels(0, INTERVALS) is None
    assert assign_labels(999_999_999, INTERVALS) is None
    assert assign_labels(20_000_000_001, INTERVALS) is None


def test_empty_intervals():
    assert assign_labels(5_000_000_000, []) is None
