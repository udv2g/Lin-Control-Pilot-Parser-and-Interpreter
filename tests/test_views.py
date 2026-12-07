# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""Frame counter, frame-type label, debug-log view, control-page log lines and arrow keys."""
import os

from PyQt5.QtCore import QCoreApplication, QEvent, Qt
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtWidgets import QApplication, QDialog

from conftest import TEST_FILES, lin_frame


def test_frame_counter(gui, open_file):
    open_file(os.path.join(TEST_FILES, "Cable_node_Ver_2_alter.txt"))   # 193 frames, 19 bad checksums
    text = gui["frame_count_widget"].text()
    assert "Valid 174" in text and "Invalid 19" in text and "N/A 0" in text
    gui["clear_all_data"](QDialog())
    assert "Valid 0" in gui["frame_count_widget"].text()


def test_slider_label_names_the_frame_type(gui, open_file):
    open_file(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"))
    gui["slider"].setValue(1)
    assert "Interpretation: SeVersionList" in gui["label"].text()


def test_debug_dialog_shows_the_log_without_copying_it(gui, open_file):
    gui["open_debug_dialog"]()
    dialog = gui["debug_dialog"]
    # the dialog draws the log's own store: opening it copies nothing
    assert dialog.text_display.store is gui["result_display"]
    dialog.close()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    # closed, it is kept (hidden) and still current when a file is loaded meanwhile
    open_file(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"))
    gui["open_debug_dialog"]()
    assert gui["debug_dialog"] is dialog
    assert dialog.text_display.toPlainText() == gui["result_display"].toPlainText()
    assert "Frame 1:" in dialog.text_display.toPlainText()
    # and a new file replaces, not appends to, what it shows
    open_file(os.path.join(TEST_FILES, "Test_FIle.log"))
    assert dialog.text_display.toPlainText() == gui["result_display"].toPlainText()
    dialog.close()


def test_control_pages_are_written_to_the_log(open_file, tmp_path):
    log = tmp_path / "control.bin"
    log.write_bytes(lin_frame(0x0F, [0, 1, 3, 1, 3, 0x10, 0xFF, 0xFF])
                    + lin_frame(0x18, [0, 1, 10, 1, 10, 0x00, 0xFF, 0xFF]))
    text = open_file(log)["result_display"].toPlainText()
    assert "EvIDStatus: ID Incomplete" in text
    assert "EvNumIDPages: 3  EvFirstIDPage: 1  EvLastIDPage: 3" in text
    assert "EvCrcStatus: CRC is transmitted" in text
    assert "SeNumJ3072Pages: 10  SeFirstJ3072Page: 1  SeLastJ3072Page: 10" in text


def test_arrow_keys(gui, open_file, monkeypatch):
    open_file(os.path.join(TEST_FILES, "LIN-CP_emu_Log_Binary.log"))
    slider, arrows = gui["slider"], gui["frame_slider_arrow_filter"]
    monkeypatch.setattr(gui["window"], "isActiveWindow", lambda: True)
    slider.setValue(10)
    left = QKeyEvent(QEvent.KeyPress, Qt.Key_Left, Qt.NoModifier)
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: None))
    assert arrows.eventFilter(gui["window"], left) is True and slider.value() == 9
    monkeypatch.setattr(QApplication, "focusWidget", staticmethod(lambda: gui["frame_input"]))
    assert arrows.eventFilter(gui["frame_input"], left) is False and slider.value() == 9


def test_crc_state_colours_are_distinct():
    from update_functions import get_crc_color
    colours = [get_crc_color(s) for s in ("Match", "Mismatch", "Pending")]
    assert colours[0] == "green" and colours[1] == "red"
    assert len(set(colours)) == 3 and colours[2] not in ("brown", "#A52A2A")
