# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""ASCII (.asc) LIN logs: frame lines "<time> Li <id> Rx 8 <8 bytes> checksum = <cs> ...".

The lines below follow the record that saej3068-emulator writes (print_LIN_record
in lincp-emu.c), including its header and timing columns.
"""
from conftest import lin_frame


def _asc(frames, start=1.0):
    lines = ["date Wed Nov 5 09:05:18.000 pm 2026", "base hex  timestamps absolute",
             "internal events logged", "Begin Triggerblock Wed Nov 5 09:05:18.000 pm 2026"]
    for n, (frame_id, data) in enumerate(frames):
        record = lin_frame(frame_id, data)
        t = start + 0.01 * n
        lines.append(f"{t:11.6f} Li {frame_id:2x}              Rx     8 "
                     + "".join(f"{b:02x} " for b in record[3:11])
                     + f" checksum = {record[11]:02x}   header time =  35, full time = 137  "
                     f"SOF = {t - 0.007073:11.6f}   BR = 19200  break = 673700 54250    CSM = enhanced")
    lines.append("End TriggerBlock")
    return "\n".join(lines) + "\n"


FRAMES = [(0x00, [2, 0x81, 0, 2, 0xFF, 0xFF, 0xFF, 0xFF]),
          (0x01, [2, 0x81, 0, 2, 0xFF, 0xFF, 0xFF, 0xFF]),
          (0x02, [2, 0xA3, 30, 30, 30, 30, 0xFF, 0xFF]),
          (0x03, [2, 0xA3, 16, 16, 16, 16, 0xFF, 0xFF]),
          (0x0F, [0, 1, 3, 1, 3, 0x10, 0xFF, 0xFF])]


def test_translation_gives_the_wire_bytes(gui):
    text = gui["translate_asc_to_text"](_asc(FRAMES))
    expected = [" ".join(f"{b:02X}" for b in lin_frame(fid, data)) for fid, data in FRAMES]
    assert text.splitlines() == expected


def test_asc_file_loads_through_the_file_button(open_file, tmp_path):
    log = tmp_path / "session.asc"
    log.write_text(_asc(FRAMES))
    g = open_file(log)
    assert g["total_frames"] == len(FRAMES)
    assert g["frame_validity_map"] == {n: True for n in range(1, len(FRAMES) + 1)}
    import globals as gui_globals
    assert gui_globals.all_frame_types == ["SeVersionList", "EvVersionList", "SeStatus", "EvStatus", "EvID"]


def test_wrong_checksum_in_the_log_is_reported(open_file, tmp_path):
    good = _asc(FRAMES[:1])
    record = lin_frame(*FRAMES[0])
    bad = good.replace(f"checksum = {record[11]:02x}", f"checksum = {(record[11] ^ 1):02x}")
    log = tmp_path / "bad.asc"
    log.write_text(bad)
    g = open_file(log)
    assert g["frame_validity_map"] == {1: False}


def _frame_line(t, frame_id, data):
    record = lin_frame(frame_id, data)
    return (f"{t:11.6f} Li {frame_id:x}               Rx     8 "
            + " ".join(f"{b:02x}" for b in record[3:11])
            + f"  checksum = {record[11]:02x}   header time =  34, full time = 133  "
            f"SOF = {t - 0.007:11.6f}   BR = 19330  break = 670328 53765    EOH = {t - 0.005:11.6f}")


# A bus log as a hardware logger writes it: CRLF line ends, a version comment,
# and bus events (wake-up, baud-rate changes, receive errors) between frames.
SE_VERSION_NA = (0x00, [0xFF, 0x81, 0, 2, 3, 0xFF, 0xFF, 0xFF])
EV_PRESENT_NA = (0x04, [0x02] + [0xFF] * 7)
BUS_EVENTS = [
    "   0.000000 Start of measurement",
    "   0.000184 Li SleepModeEvent 0 starting up in wake mode",
    "   0.005223 Li Dominant signal detected        5000 microseconds  SOF =    0.000223   BR = 19200",
    "   3.651014 Li Dominant signal finished     3650790 microseconds  SOF =    0.000223   BR = 19200",
    "   3.652167 Li              Baudrate    19200",
    "   3.652167 Li              RcvError: framing error during bus idle phase             char = 04"
    "  StateReason = 20  ShortError = 1  DlcTimeout = 0  HasDatabytes = 0  SOF =    0.000000   BR = 19200",
    "   3.652220 Li WakeupFrame     Rx       00  SOF =    3.651953   BR = 19200  LengthCode = 0",
    "   4.295180 Li Unexpected wakeup: approx. 417 us  SOF =    4.294660   BR = 19200",
    "   4.303091 Li              Baudrate    19330",
]


def _logger_asc():
    lines = ["date Thu Sep 17 01:50:55.917 pm 2026", "base hex  timestamps absolute",
             "internal events logged", "// version 10.0.1",
             "Begin TriggerBlock Thu Sep 17 01:50:55.917 pm 2026", *BUS_EVENTS,
             _frame_line(4.31, *SE_VERSION_NA),
             "   4.32 Li              RcvError: unexpected byte during bus idle phase           char = fc"
             "  StateReason = 10  ShortError = 1  DlcTimeout = 0  HasDatabytes = 0  SOF =    0.000000   BR = 19330",
             _frame_line(4.33, *EV_PRESENT_NA),
             "End TriggerBlock"]
    return "\r\n".join(lines) + "\r\n"


def test_bus_events_and_crlf_are_skipped(gui):
    text = gui["translate_asc_to_text"](_logger_asc())
    assert text.splitlines() == [" ".join(f"{b:02X}" for b in lin_frame(*f))
                                 for f in (SE_VERSION_NA, EV_PRESENT_NA)]


def test_coloured_values_keep_their_indent(open_file, tmp_path):
    log = tmp_path / "logger.asc"
    log.write_bytes(_logger_asc().encode())
    g = open_file(log)
    assert g["frame_validity_map"] == {1: True, 2: True}
    lines = g["result_display"].toPlainText().splitlines()
    # N/A is drawn grey, which makes the line HTML; its indent must survive
    assert "    SeSelectedVersion: N/A" in lines
    assert [l for l in lines if "EvPresentCurrent" in l and "Interpretation" not in l] == [
        f"    EvPresentCurrent{n}: N/A" for n in ("L1", "L2", "L3", "N")]
    # every line is a frame heading or indented by 2 or 4 real spaces
    for line in lines:
        if line and not line.startswith("Frame "):
            assert line.startswith(("  ", "    ")) and line.lstrip(" ")[0] != "&", line
            assert len(line) - len(line.lstrip(" ")) in (2, 4), line
            assert "\xa0" not in line, line


def test_asc_without_lin_frames_is_reported(open_file, tmp_path):
    log = tmp_path / "empty.asc"
    log.write_text("date Wed Nov 5 09:05:18.000 pm 2026\nbase hex  timestamps absolute\n")
    g = open_file(log)
    assert "No supported LIN frames" in g["result_display"].toPlainText()
    assert g["total_frames"] == 0
