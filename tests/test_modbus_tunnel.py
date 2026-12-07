# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""Modbus messages tunnelled through the J3072 frames (J3068/2 11.1.1.4, 11.1.1.5, 11.2).

A message starts on page 97 and continues on the following pages, 7 bytes per
page; only the last fragment is padded with FF and no length is sent.
"""
from conftest import lin_frame
from data_processing import ModbusTunnel, modbus_crc16


def _rtu(body):
    crc = modbus_crc16(body)
    return list(body) + [crc & 0xFF, crc >> 8]


def _pages(message, first=97):
    pages = []
    for i in range(0, len(message), 7):
        chunk = message[i:i + 7]
        pages.append([first + i // 7] + chunk + [0xFF] * (7 - len(chunk)))
    return pages


def _feed(tunnel, pages):
    for p in pages:
        tunnel.feed(p)


def test_crc16_check_value():
    # published check value of CRC-16/MODBUS for the ASCII string "123456789"
    assert modbus_crc16(b"123456789") == 0x4B37


def test_ff_inside_a_message_is_data():
    # read-holding-registers response carrying 0xFFFF and 0x00FF
    msg = _rtu([0x01, 0x03, 0x04, 0xFF, 0xFF, 0x00, 0xFF])
    t = ModbusTunnel()
    _feed(t, _pages(msg) + [[97, 0x01, 0x03, 0x00, 0x00, 0x00, 0x01, 0x84]])   # next message starts
    assert t.messages[0] == " ".join(f"{b:02X}" for b in msg) + "  (CRC OK)"


def test_crc_ending_in_ff_is_kept():
    body = next([0x01, 0x03, 0x02, 0x00, v] for v in range(256)
                if modbus_crc16([0x01, 0x03, 0x02, 0x00, v]) >> 8 == 0xFF)
    msg = _rtu(body)
    assert msg[-1] == 0xFF
    t = ModbusTunnel()
    _feed(t, _pages(msg))
    assert t.text() == " ".join(f"{b:02X}" for b in msg) + "  (CRC OK)"


def test_a_page_polled_twice_is_counted_once():
    msg = _rtu(list(range(1, 20)))
    pages = _pages(msg)
    t = ModbusTunnel()
    _feed(t, [pages[0], pages[0], pages[1], pages[1], pages[2]])
    assert t.text().endswith("(CRC OK)")
    assert t.text().split("  ")[0] == " ".join(f"{b:02X}" for b in msg)


def test_a_missing_page_marks_the_message_incomplete():
    msg = _rtu(list(range(1, 20)))
    pages = _pages(msg)
    t = ModbusTunnel()
    _feed(t, [pages[0], pages[2]])
    assert t.text().endswith("(incomplete: a page is missing)")


def test_other_pages_are_ignored():
    t = ModbusTunnel()
    assert t.feed([1, 0, 0, 0, 0, 0, 0, 0]) is False and t.feed([134] + [0] * 7) is False
    assert t.text() == ""


def test_gui_shows_each_direction(gui, open_file, tmp_path):
    request = _rtu([0x01, 0x03, 0x9C, 0x40, 0x00, 0x02])
    response = _rtu([0x01, 0x03, 0x04, 0x53, 0x75, 0x6E, 0xFF])
    log = tmp_path / "tunnel.bin"
    log.write_bytes(b"".join(lin_frame(0x18, p) for p in _pages(request))
                    + b"".join(lin_frame(0x17, p) for p in _pages(response)))
    open_file(log)
    gui["open_debug_dialog"]()
    dialog = gui["debug_dialog"]
    tabs = [dialog.tab_widget.tabText(i) for i in range(dialog.tab_widget.count())]
    assert tabs == ["Debug Info", "Recent Data", "Modbus EV to SE", "Modbus SE to EV"]
    assert dialog.modbus_send_edit.toPlainText() == " ".join(f"{b:02X}" for b in response) + "  (CRC OK)"
    assert dialog.modbus_recv_edit.toPlainText() == " ".join(f"{b:02X}" for b in request) + "  (CRC OK)"
    dialog.close()
