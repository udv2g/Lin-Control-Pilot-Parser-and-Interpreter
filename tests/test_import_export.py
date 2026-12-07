# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""Times from .asc, pcap and timestamped hex logs in the views, the load
progress bar, saving as hex/ASC/pcap,
skipped panel redraws, and a live session over a pseudo-terminal (no hardware)."""
import os
import struct
import sys
import time

import pytest
from PyQt5.QtWidgets import QDialog, QFileDialog, QTextEdit

from conftest import TEST_FILES, lin_frame
import globals as gui_globals
from log_formats import read_asc, read_pcap

FRAMES = [(0x00, [2, 0x81, 0, 2, 0xFF, 0xFF, 0xFF, 0xFF]),
          (0x01, [2, 0x81, 0, 2, 0xFF, 0xFF, 0xFF, 0xFF]),
          (0x02, [2, 0xA3, 30, 30, 30, 30, 0xFF, 0xFF]),
          (0x02, [2, 0xA3, 30, 30, 30, 30, 0xFF, 0xFF])]
TIMES = [4.303091, 4.325317, 4.347056, 4.447056]


def _asc(tmp_path):
    lines = ["date Thu Sep 17 01:50:55.917 pm 2026", "base hex  timestamps absolute",
             "Begin TriggerBlock Thu Sep 17 01:50:55.917 pm 2026"]
    for t, (fid, data) in zip(TIMES, FRAMES):
        rec = lin_frame(fid, data)
        lines.append(f"{t:11.6f} Li {fid:x}  Rx 8 " + " ".join(f"{b:02x}" for b in rec[3:11])
                     + f"  checksum = {rec[11]:02x}")
    path = tmp_path / "timed.asc"
    path.write_text("\r\n".join(lines) + "\r\n")
    return path


def _save_as(gui, monkeypatch, path):
    monkeypatch.setattr(QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(path), "")))
    gui["save_live_data_log"]()


def test_asc_times_fill_the_views(gui, open_file, tmp_path):
    g = open_file(_asc(tmp_path))
    lines = g["result_display"].toPlainText().splitlines()
    assert lines[:2] == ["Frame 1:", "  Time: (4.303s)"]
    assert gui_globals.frame_time_active and g["reset_time_button"].isEnabled()
    # the Recent Data average for SeStatus is the gap the log gives (0.1 s)
    g["open_debug_dialog"]()
    assert "0.100s" in g["debug_dialog"].recent_data_edit.toPlainText()
    g["debug_dialog"].close()
    # Reset Timer works on a log with times: frame 3 becomes zero
    g["slider"].setValue(3)
    g["reset_live_data_timer"]()
    assert gui_globals.frame_time_by_number[3] == gui_globals.live_data_start_time
    # a log without times switches the time view off again
    open_file(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"))
    assert not gui_globals.frame_time_active and not g["reset_time_button"].isEnabled()
    assert not gui_globals.frame_time_by_number


def test_progress_bar_reaches_the_end(gui, open_file, monkeypatch):
    calls = []
    original = gui["LoadingDialog"].set_progress
    monkeypatch.setattr(gui["LoadingDialog"], "set_progress",
                        lambda self, done, total: (calls.append((done, total)), original(self, done, total)))
    g = open_file(os.path.join(TEST_FILES, "CRC32_Match_test_fixed_emulator.log"))
    assert calls and calls[-1] == (calls[-1][1], calls[-1][1])
    assert calls[-1][1] >= g["total_frames"] == 3418
    assert all(a[0] <= b[0] for a, b in zip(calls, calls[1:]))


def test_large_log_loads_quickly(gui, open_file):
    # 3,418 frames took about 10 s before (a deep copy of the state per frame
    # and a layout per log line); about 1 s now.
    start = time.monotonic()
    open_file(os.path.join(TEST_FILES, "CRC32_Match_test_fixed_emulator.log"))
    assert time.monotonic() - start < 6


def test_save_as_asc_pcap_and_hex(gui, open_file, monkeypatch, tmp_path):
    g = open_file(_asc(tmp_path))
    _save_as(g, monkeypatch, tmp_path / "out.asc")
    log = read_asc((tmp_path / "out.asc").read_text())
    assert [round(t, 6) for t, _, _, _ in log.frames] == TIMES          # start of measurement kept
    assert [rec for _, _, rec in log.records()] == [list(lin_frame(f, d)) for f, d in FRAMES]

    _save_as(g, monkeypatch, tmp_path / "out")                          # no extension: first type, hex log
    assert (tmp_path / "out.log").read_text().splitlines() == [
        " ".join(f"{b:02X}" for b in lin_frame(f, d)) for f, d in FRAMES]

    _save_as(g, monkeypatch, tmp_path / "out.pcap")
    data = (tmp_path / "out.pcap").read_bytes()
    assert struct.unpack_from("<I", data, 20)[0] == 212                 # link type LIN
    assert len(data) == 24 + len(FRAMES) * (16 + 16)


def test_pcap_opens_with_its_times(gui, open_file, monkeypatch, tmp_path):
    g = open_file(_asc(tmp_path))
    _save_as(g, monkeypatch, tmp_path / "saved.pcap")
    decoded = [l for l in g["result_display"].toPlainText().split("Data saved", 1)[0].strip().splitlines()
               if "Time:" not in l]
    asked = []
    monkeypatch.setattr(gui["FormatSelectionDialog"], "exec_", lambda self: asked.append(1))
    open_file(tmp_path / "saved.pcap")
    assert not asked                                      # no format question for a pcap
    assert g["total_frames"] == len(FRAMES) and gui_globals.frame_time_active
    lines = g["result_display"].toPlainText().splitlines()
    assert lines[:2] == ["Frame 1:", "  Time: (0.000s)"]  # zero at the first packet
    assert gui_globals.frame_time_by_number[4] - gui_globals.frame_time_by_number[1] == pytest.approx(
        TIMES[3] - TIMES[0], abs=1e-6)
    assert [l for l in lines if "Time:" not in l][:len(decoded)] == decoded   # decoded the same


def test_pcap_of_another_link_type_says_so(gui, open_file, tmp_path):
    path = tmp_path / "can.pcap"
    path.write_bytes(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 227))
    open_file(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"))
    g = open_file(path)
    assert "not LIN (212)" in g["result_display"].toPlainText()
    assert g["total_frames"] == 0                         # the previous file's frames are gone


def test_timed_hex_capture_keeps_its_times(gui, open_file, monkeypatch, tmp_path):
    reads = []
    for i, (fid, data) in enumerate(FRAMES):
        reads.append(f"{1796063354 + TIMES[i]:.6f}  " + " ".join(f"{b:02X}" for b in lin_frame(fid, data)))
    path = tmp_path / "capture.txt"
    path.write_text("# raw capture\n# connection a\n" + "\n".join(reads) + "\n")
    asked = []
    monkeypatch.setattr(gui["FormatSelectionDialog"], "exec_", lambda self: asked.append(1))
    g = open_file(path)
    assert not asked and g["total_frames"] == len(FRAMES)
    assert gui_globals.frame_time_active and g["reset_time_button"].isEnabled()
    assert gui_globals.live_data_start_time == pytest.approx(1796063354 + TIMES[0])
    assert "Frame 4:\n  Time: (0.144s)" in g["result_display"].toPlainText()
    assert "4 serial reads" in g["result_display"].toPlainText()
    _save_as(g, monkeypatch, tmp_path / "capture.pcap")
    back = read_pcap((tmp_path / "capture.pcap").read_bytes()).records
    assert [round(t - back[0][0], 6) for t, _, _ in back] == [round(t - TIMES[0], 6) for t in TIMES]


def test_saving_a_log_without_times_says_so(gui, open_file, monkeypatch, tmp_path):
    g = open_file(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"))
    _save_as(g, monkeypatch, tmp_path / "untimed.asc")
    assert "had no times" in g["result_display"].toPlainText().splitlines()[-1]
    assert len(read_asc((tmp_path / "untimed.asc").read_text()).frames) == g["total_frames"]


def test_panels_skip_unchanged_content(gui):
    widget = QTextEdit()
    calls = []
    original = widget.setHtml
    widget.setHtml = lambda html: (calls.append(html), original(html))
    gui["skip_unchanged_content"](widget)
    for html in ("a", "a", "b", "b"):
        widget.setHtml(html)
    widget.clear()
    widget.setHtml("b")
    assert calls == ["a", "b", "b"]


@pytest.mark.skipif(sys.platform == "win32", reason="needs a POSIX pseudo-terminal")
def test_live_session_over_a_pty(gui, monkeypatch, tmp_path):
    import pty
    import tty
    master, slave = pty.openpty()
    tty.setraw(slave)
    dialog_class = gui["SerialPortSelectionDialog"]
    monkeypatch.setattr(dialog_class, "exec_", lambda self: QDialog.Accepted)
    monkeypatch.setattr(dialog_class, "selected_port", lambda self: os.ttyname(slave))
    monkeypatch.setattr(dialog_class, "selected_buffer_frames", lambda self: "100")
    data = open(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"), "rb").read()
    try:
        gui["clear_all_data"](QDialog())
        gui["live_data_button"].setChecked(True)
        gui["toggle_live_data"]()
        gui["timer"].stop()                                  # tick by hand
        gui["open_debug_dialog"]()
        for off in range(0, len(data), 60):
            os.write(master, data[off:off + 60])
            time.sleep(0.003)
            gui["read_from_serial"]()
        frames = gui["total_frames"]
        assert frames == len(data) // 12
        assert sorted(gui_globals.frame_time_by_number) == list(range(1, frames + 1))
        # the debug dialog follows the live log without a copy
        assert gui["debug_dialog"].text_display.toPlainText() == gui["result_display"].toPlainText()
        assert f"Frame {frames}:" in gui["debug_dialog"].text_display.toPlainText()
        _save_as(gui, monkeypatch, tmp_path / "live.pcap")
        assert len((tmp_path / "live.pcap").read_bytes()) == 24 + frames * 32
    finally:
        gui["live_data_button"].setChecked(False)
        gui["toggle_live_data"]()
        gui["debug_dialog"].close()
        os.close(master)
        os.close(slave)


def test_format_dialog_lists_the_capture_formats(gui):
    dialog = gui["FormatSelectionDialog"](None)
    assert "Wireshark" in dialog.radio_pcap.text() and "pcapng" in dialog.radio_pcap.text()
    assert "Timestamped" in dialog.radio_timed.text()
    assert dialog.selected_capture() is None


@pytest.mark.parametrize("choice,message", [
    ("radio_pcap", "not a pcap or pcapng file"),
    ("radio_timed", "not a timestamped hex capture")])
def test_capture_format_chosen_for_another_file_says_so(gui, open_file, monkeypatch, tmp_path, choice, message):
    path = tmp_path / "plain.log"
    path.write_text("\n".join(" ".join(f"{b:02X}" for b in lin_frame(f, d)) for f, d in FRAMES))
    open_file(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"))

    def choose(self):
        getattr(self, choice).setChecked(True)
        return QDialog.Accepted
    monkeypatch.setattr(gui["FormatSelectionDialog"], "exec_", choose)
    g = open_file(path)
    assert message in g["result_display"].toPlainText()
    assert g["total_frames"] == 0                         # the previous file's frames are gone

