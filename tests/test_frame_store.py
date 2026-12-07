# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""The compact stores behind the log, the decoded state, frame flags and frame times."""
import io
import os
import random

import pytest
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QTextEdit

from conftest import TEST_FILES
from frame_store import (FrameFlags, FrameRecords, FrameTimes, LogStore, StateHistory, TimedFrames,
                         html_to_plain)


@pytest.fixture(scope="module")
def qt_app():
    return QApplication.instance() or QApplication([])


def test_plain_text_of_html_lines_matches_qt(gui, open_file):
    """Every HTML line the decoder writes for the test logs reads the same as a QTextEdit shows it."""
    lines = {"  <b>bold</b>   and  <i>spaced</i>  ", "a &amp; b &lt;c&gt;", "<b>x</b>&nbsp;",
             "<span style='color:red;'>A</span>&nbsp;&nbsp;B", "<b>x</b> <br> y ", "   <b>Indented:</b> 1",
             "<b>x</b>\t", " <b>x </b>"}
    for name in sorted(os.listdir(TEST_FILES)):
        store = open_file(os.path.join(TEST_FILES, name))["result_display"]
        for number in range(store.count):
            shown, _ = store.line(number)
            if Qt.mightBeRichText(shown):
                lines.add(shown)
    store = LogStore()
    for line in sorted(lines):
        store.append(line)
    edit = QTextEdit()
    for number in range(store.count):
        edit.append(store.line(number)[0])
    assert store.toPlainText() == edit.toPlainText()
    assert len(lines) > 50


def test_log_store_lines_blocks_and_search(qt_app):
    store = LogStore()
    store.BLOCK = 16                                    # many blocks, some cached, some not
    expected = []
    for n in range(1000):
        store.append(f"Frame {n}:")
        store.append(f"  <b>Value:</b> <span style='color:green;'>{n % 7}</span>")
        store.append(f"plain\nsplit {n}" if n % 100 == 0 else "")
        expected += [f"Frame {n}:", f"  Value: {n % 7}"]
        expected += ["plain", f"split {n}"] if n % 100 == 0 else [""]
    assert store.count == len(expected)
    assert store.toPlainText() == "\n".join(expected)
    assert list(store.plain_lines(5, 40)) == expected[5:40]
    assert store.line(1)[0].startswith('<span style="white-space:pre">  </span><b>')
    out = io.StringIO()
    store.write_plain(out)
    assert out.getvalue() == "\n".join(expected)
    lines, offsets = store.search("FRAME 99")
    hits = [(i, line.lower().find("frame 99")) for i, line in enumerate(expected) if "frame 99" in line.lower()]
    assert list(zip(lines, offsets)) == hits and len(hits) == 11      # 99 and 990-999
    lines, offsets = store.search("1")
    assert len(lines) == sum(line.count("1") for line in expected)
    version = store.version
    store.clear()
    assert store.count == 0 and store.toPlainText() == "" and store.version != version
    store.append("x")
    assert store.version not in (version, version + 1)


def test_state_history_matches_full_copies():
    rng = random.Random(1)
    current = {}
    history = StateHistory(current)
    expected = {}
    for frame in range(1, 400):
        for _ in range(rng.randrange(0, 6)):
            key = f"k{rng.randrange(40)}"
            history.set(key, rng.choice(["Complete", "Error", 30, (1, 2)]), frame)
        if rng.random() < 0.8:                               # only valid frames are recorded
            history.take(frame)
            expected[frame] = dict(current)
    for selected in range(0, 402):
        recorded = [f for f in expected if f <= selected]
        got = history.upto(selected)
        if not recorded:
            assert got == []
            continue
        (frame, state), = got
        assert frame == recorded[-1] and dict(state) == expected[frame]
        assert ("k0" in state) == ("k0" in expected[frame]) and len(state) == len(expected[frame])
        assert state.get("missing", "d") == "d"
    history.reset()
    assert current == {} and history.upto(500) == []


def test_frame_flags_and_times_act_like_dicts():
    flags, times = FrameFlags(), FrameTimes()
    flags[3], flags[1], flags[3] = False, True, True
    times[2], times[5] = 10.5, 11.0
    assert flags == {1: True, 3: True} and flags.get(2) is None and flags[1] is True
    assert times == {2: 10.5, 5: 11.0} and times.get(4) is None and sorted(times) == [2, 5]
    del flags[1]
    assert dict(flags) == {3: True} and len(flags) == 1
    flags.clear()
    times.clear()
    assert not flags and not times


def test_timed_frames_bisect_and_slice():
    import bisect
    timed = TimedFrames([(1, 0.5), (4, 0.75), (9, 1.0)])
    assert bisect.bisect_right(timed, 4, key=lambda x: x[0]) == 2
    assert timed[1:] == [(4, 0.75), (9, 1.0)] and timed == [(1, 0.5), (4, 0.75), (9, 1.0)]


def test_frame_records_round_trip():
    records = FrameRecords()
    data = [(1.5, "frame", bytes(range(12))), (None, "header", b"\x00\x55\xc4"), (2.0, "header", b"\x00\x55\x80\x01")]
    for record in data:
        records.append(record)
    assert list(records) == data and records[-1] == data[-1] and len(records) == 3
    records.clear()
    assert not records
