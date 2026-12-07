# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""A header that no node answers (break, sync, PID, then the next header) on a real bus.

The parser took 12 bytes after every header, so an unanswered header swallowed
the next header and the frame after it was lost as well.
"""
from conftest import lin_frame
from data_processing import parse_data_stream


def _hex(raw):
    return [f"{b:02X}" for b in raw]


GOOD = lin_frame(0x10, [0x50, 0x11, 0x41, 0x4D, 0x50, 0x46, 0x4F, 0x00])
SECOND = lin_frame(0x02, [2, 0xA3, 30, 30, 30, 30, 0xFF, 0xFF])


def test_unanswered_header_does_not_eat_the_next_frame():
    stream = bytes([0x00, 0x55, 0x03]) + GOOD + bytes([0x00, 0x55, 0xCF]) + SECOND
    chunks, rest = parse_data_stream(_hex(stream))
    assert [(t, c) for t, c in chunks] == [("header", ["00", "55", "03"]), ("frame", _hex(GOOD)),
                                           ("header", ["00", "55", "CF"]), ("frame", _hex(SECOND))]
    assert rest == []


def test_00_55_inside_a_valid_frame_is_not_split():
    inner = lin_frame(0x02, [2, 0x00, 0x55, 30, 30, 30, 0xFF, 0xFF])
    chunks, _ = parse_data_stream(_hex(inner + SECOND))
    assert [t for t, _ in chunks] == ["frame", "frame"]


def test_gui_reports_the_header_and_decodes_the_frame(open_file, tmp_path):
    log = tmp_path / "bus.bin"
    log.write_bytes(bytes([0x00, 0x55, 0x03]) + GOOD + SECOND)
    g = open_file(log)
    assert g["total_frames"] == 2
    assert g["frame_validity_map"] == {1: True, 2: True}
    assert "Header without response: 00 55 03" in g["result_display"].toPlainText()
