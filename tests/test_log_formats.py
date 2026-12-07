# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""ASC in and out, pcap/pcapng in and out (link type LIN), timestamped hex
captures."""
import io
import os
import shutil
import struct
import subprocess
from datetime import datetime

import pytest

from conftest import lin_frame
import log_formats
from log_formats import (is_pcap, is_timed_hex, read_asc, read_pcap,
                         read_timed_hex, write_asc, write_pcap)

GOOD = list(lin_frame(0x02, [2, 0xA3, 30, 30, 30, 30, 0xFF, 0xFF]))
DIAG = list(lin_frame(0x3C, [0, 1, 2, 3, 4, 5, 6, 7]))      # classic checksum
BAD = GOOD[:11] + [GOOD[11] ^ 1]
NO_RESPONSE = [0x00, 0x55, GOOD[2]]


def _line(t, frame, base=16):
    fmt = "{:x}" if base == 16 else "{:d}"
    return (f"{t:11.6f} Li {fmt.format(frame[2] & 0x3F)}  Rx 8 "
            + " ".join(fmt.format(b) for b in frame[3:11]) + f" checksum = {fmt.format(frame[11])}")


def test_read_asc_absolute_hex():
    log = read_asc("date Thu Sep 17 01:50:55.917 pm 2026\r\nbase hex  timestamps absolute\r\n"
                   + _line(4.303091, GOOD) + "\r\n" + _line(4.325317, DIAG) + "\r\n")
    assert log.start == datetime(2026, 9, 17, 13, 50, 55, 917000)
    assert [(t, rec) for t, _, rec in log.records()] == [
        (log.start.timestamp() + 4.303091, GOOD), (log.start.timestamp() + 4.325317, DIAG)]
    assert log.skipped == 0


def test_read_asc_decimal_relative_and_24_hour_date():
    content = "\n".join([
        "date Thu Sep 17 13:50:55.917 2026",
        "base dec  timestamps relative",
        "   1.000000 Li              Baudrate    19200",        # counts for relative time
        _line(0.5, GOOD, base=10),
        _line(0.25, DIAG, base=10),
    ])
    log = read_asc(content)
    assert log.start == datetime(2026, 9, 17, 13, 50, 55, 917000)
    assert [(t, f) for t, f, _, _ in log.frames] == [(1.5, 0x02), (1.75, 0x3C)]
    assert [rec for _, _, rec in log.records()] == [GOOD, DIAG]


def test_read_asc_counts_unreadable_frame_lines():
    content = _line(1.0, GOOD) + "\n" + "   2.000000 Li 2  Rx 8 01 02 03 checksum = 00\n"
    log = read_asc(content)
    assert len(log.frames) == 1 and log.skipped == 1
    assert log.start is None and log.start_epoch() == 0.0


def test_asc_round_trip_keeps_bytes_and_times():
    start = datetime(2026, 9, 17, 13, 50, 55, 917000).timestamp()
    records = [(start + 4.303091, "frame", GOOD), (start + 4.31, "header", NO_RESPONSE),
               (start + 4.325317, "frame", BAD)]
    out = io.StringIO()
    write_asc(records, out, start=start)
    text = out.getvalue()
    assert "// " in text and "header without response: id 2" in text
    log = read_asc(text)
    assert log.start == datetime(2026, 9, 17, 13, 50, 55, 917000)
    assert [(round(t, 6), f) for t, f, _, _ in log.frames] == [(4.303091, 0x02), (4.325317, 0x02)]
    assert [rec for _, _, rec in log.records()] == [GOOD, BAD]     # a wrong checksum stays wrong


def test_asc_export_of_frames_without_times_says_so():
    out = io.StringIO()
    write_asc([(None, "frame", GOOD), (None, "frame", DIAG)], out)
    assert "no times" in out.getvalue()
    assert [round(t, 6) for t, _, _, _ in read_asc(out.getvalue()).frames] == [0.0, 0.01]


def _pcap_packets(data):
    magic, major, minor, _, _, snaplen, linktype = struct.unpack_from("<IHHiIII", data)
    assert (magic, major, minor, linktype) == (0xA1B2C3D4, 2, 4, 212)
    packets, pos = [], 24
    while pos < len(data):
        sec, usec, incl, orig = struct.unpack_from("<IIII", data, pos)
        packets.append((sec + usec / 1e6, data[pos + 16:pos + 16 + incl]))
        pos += 16 + incl
    return packets


def test_pcap_lin_header():
    out = io.BytesIO()
    write_pcap([(100.25, "frame", GOOD), (100.5, "frame", DIAG), (100.75, "frame", BAD),
                (101.0, "header", NO_RESPONSE)], out)
    packets = _pcap_packets(out.getvalue())
    assert [t for t, _ in packets] == [100.25, 100.5, 100.75, 101.0]
    good, diag, bad, header = (p for _, p in packets)
    # revision, 3 reserved, length<<4 | type<<2 | checksum type, PID, checksum, errors, data
    assert good == bytes([1, 0, 0, 0, 0x82, GOOD[2], GOOD[11], 0]) + bytes(GOOD[3:11])
    assert diag[4] == 0x81                                  # classic checksum for id 0x3C
    assert bad[4] == 0x80 and bad[7] == 0x08                # checksum type unknown, checksum error
    assert header == bytes([1, 0, 0, 0, 0, GOOD[2], 0, 0x01])  # no slave response


TSHARK = shutil.which("tshark") or next(
    (p for p in ("/Applications/Wireshark.app/Contents/MacOS/tshark",) if os.path.exists(p)), None)


@pytest.mark.skipif(TSHARK is None, reason="Wireshark's tshark is not installed")
def test_wireshark_reads_the_pcap(tmp_path):
    path = tmp_path / "lin.pcap"
    with open(path, "wb") as f:
        write_pcap([(100.25, "frame", GOOD), (100.75, "frame", BAD), (101.0, "header", NO_RESPONSE)], f)
    fields = subprocess.run(
        [TSHARK, "-r", str(path), "-T", "fields", "-e", "lin.frame_id", "-e", "lin.checksum_type",
         "-e", "lin.errors.checksum_error", "-e", "lin.errors.no_slave_response", "-e", "data.data"],
        capture_output=True, text=True, check=True).stdout.split("\n")
    rows = [line.split("\t") for line in fields if line]
    assert rows[0][:2] == ["0x02", "2"] and rows[0][4] == bytes(GOOD[3:11]).hex()
    assert rows[1][1:3] in (["0", "True"], ["0", "1"])
    assert rows[2][3] in ("True", "1")


def test_pcap_read_round_trip():
    stray = NO_RESPONSE + [0x80]                            # a response cut short
    records = [(100.25, "frame", GOOD), (100.5, "header", NO_RESPONSE),
               (100.625, "header", stray), (100.75, "frame", BAD), (101.0, "frame", DIAG)]
    out = io.BytesIO()
    write_pcap(records, out)
    assert is_pcap(out.getvalue())
    log = read_pcap(out.getvalue())
    assert log.records == records and log.events == log.skipped == 0


def _block(block_type, body):
    body += b"\0" * (-len(body) % 4)
    return struct.pack("<II", block_type, len(body) + 12) + body + struct.pack("<I", len(body) + 12)


def test_pcapng_with_nanosecond_times_and_events():
    shb = _block(0x0A0D0D0A, struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1))
    idb = _block(1, struct.pack("<HHI", 212, 0, 0) + struct.pack("<HHB3x", 9, 1, 9) + b"\0" * 4)
    ticks = 1_700_000_000_123_456_789

    def epb(packet, t=ticks):
        return _block(6, struct.pack("<IIIII", 0, t >> 32, t & 0xFFFFFFFF, len(packet), len(packet))
                      + packet)
    good = bytes([1, 0, 0, 0, 0x82, GOOD[2], GOOD[11], 0]) + bytes(GOOD[3:11])
    wakeup = bytes([1, 0, 0, 0, 0x4C, 0, 0, 0]) + b"\xb0\xb0\x00\x01"
    short = bytes([1, 0, 0, 0, 0x22, GOOD[2], 0, 0]) + b"\1\2"
    log = read_pcap(shb + idb + epb(good) + epb(wakeup) + epb(short))
    assert log.records == [(pytest.approx(ticks / 1e9, abs=1e-6), "frame", GOOD)]
    assert (log.events, log.skipped) == (1, 1)


def test_pcap_of_another_link_type_is_refused():
    data = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 227)
    with pytest.raises(ValueError, match="227, not LIN"):
        read_pcap(data)


@pytest.mark.skipif(TSHARK is None, reason="Wireshark is not installed")
def test_pcapng_written_by_wireshark(tmp_path):
    records = [(100.25, "frame", GOOD), (100.5, "header", NO_RESPONSE), (100.75, "frame", BAD)]
    with open(tmp_path / "lin.pcap", "wb") as f:
        write_pcap(records, f)
    editcap = os.path.join(os.path.dirname(TSHARK), "editcap")
    subprocess.run([editcap, "-F", "pcapng", str(tmp_path / "lin.pcap"), str(tmp_path / "lin.pcapng")],
                   check=True)
    assert read_pcap((tmp_path / "lin.pcapng").read_bytes()).records == records


def _hex(frame):
    return " ".join(f"{b:02X}" for b in frame)


def test_timed_hex_capture():
    content = "\n".join([
        "# a raw capture",
        "# connection one",
        "1796063354.298764  11 53 " + _hex(GOOD),            # garbage, then a frame
        "1796063354.405552  " + _hex(DIAG[:5]),               # a frame split across reads
        "1796063354.514660  " + _hex(DIAG[5:]) + " " + _hex(NO_RESPONSE) + " " + _hex(GOOD[:6]),
        "1796063354.622000  " + _hex(GOOD[6:]) + " " + _hex(GOOD[:4]),
        "# connection two",                                   # the last 4 bytes are dropped
        "1796063400.000000  " + _hex(BAD).lower(),
        "1796063400.100000",                                  # a read with no bytes
    ])
    assert is_timed_hex(content)
    log = read_timed_hex(content)
    assert (log.reads, log.connections, log.dropped) == (6, 2, 4)
    assert log.start == 1796063354.298764
    assert [(kind, [int(b, 16) for b in data], t) for (kind, data), t in zip(log.chunks, log.times)] == [
        ("garbage", [0x11, 0x53], 1796063354.298764),
        ("frame", GOOD, 1796063354.298764),
        ("frame", DIAG, 1796063354.514660),                   # time of the read with its last byte
        ("header", NO_RESPONSE, 1796063354.514660),
        ("frame", GOOD, 1796063354.622),
        ("frame", BAD, 1796063400.0)]


def test_plain_hex_logs_are_not_timed_hex():
    assert not is_timed_hex(_hex(GOOD) + "\n" + _hex(DIAG))
    assert not is_timed_hex("".join(f"{b:02X}" for b in GOOD))
    assert not is_timed_hex("# only a comment\n")
