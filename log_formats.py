# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""Log formats other than plain hex text: ASCII (.asc) bus logs in and out,
pcap and pcapng (link type LIN) in and out, and timestamped hex captures in.

A record is (time, kind, data):
  time  seconds since 1970 (a float), or None when the source carried no time
  kind  "frame" (12 bytes: break, sync, PID, 8 data bytes, checksum) or
        "header" (break, sync, PID that no node answered)
  data  the record's bytes as ints
"""
import re
import struct
from datetime import datetime

from data_processing import compute_lin_enhanced_checksum, parse_data_stream

# ---------------------------------------------------------------- ASC input

_DATE_FORMATS = ("%a %b %d %I:%M:%S.%f %p %Y", "%a %b %d %H:%M:%S.%f %Y",
                 "%a %b %d %I:%M:%S %p %Y", "%a %b %d %H:%M:%S %Y")


def _parse_asc_date(text):
    """The start of measurement from a "date ..." header line, or None."""
    text = " ".join(text.split())
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


class AscLog:
    """A parsed .asc log: start (datetime or None) and frames, a list of
    (seconds after the start, frame_id, 8 data bytes, checksum)."""

    def __init__(self, start, frames, skipped):
        self.start = start
        self.frames = frames
        self.skipped = skipped          # LIN frame lines that could not be read

    def start_epoch(self):
        return self.start.timestamp() if self.start else 0.0

    def records(self):
        """(time since 1970, "frame", 12 bytes) for each frame, in order."""
        base = self.start_epoch()
        out = []
        for t, frame_id, data, checksum in self.frames:
            _, pid = compute_lin_enhanced_checksum(frame_id, data)
            out.append((base + t, "frame", [0x00, 0x55, pid, *data, checksum]))
        return out


def read_asc(content):
    """Read an ASCII bus log.

    Header lines set the start time ("date ..."), the number base of ids and
    bytes ("base hex" or "base dec") and whether times are absolute (from the
    start of measurement) or relative (from the previous event).  LIN frame
    lines are "<time> Li <id> Rx|Tx <dlc> <dlc bytes> checksum = <cs> ...";
    every other event (wake-up, baud rate, receive errors, ...) is skipped but
    still counts for relative times.
    """
    start = None
    base = 16
    relative = False
    clock = 0.0
    frames = []
    skipped = 0
    for line in content.splitlines():
        cols = line.split()
        if not cols:
            continue
        head = cols[0].lower()
        if head == "date":
            start = start or _parse_asc_date(line.split(None, 1)[1] if len(cols) > 1 else "")
            continue
        if head == "base" and len(cols) >= 2:
            base = 10 if cols[1].lower() == "dec" else 16
            if "relative" in (c.lower() for c in cols[2:]):
                relative = True
            continue
        try:
            t = float(cols[0])
        except ValueError:
            continue
        clock = clock + t if relative else t
        if len(cols) < 5 or cols[1].lower() != "li" or cols[3].lower() not in ("rx", "tx"):
            continue
        try:
            frame_id = int(cols[2], base)
            dlc = int(cols[4])
        except ValueError:
            continue                    # e.g. "Li WakeupFrame Rx 00"
        try:
            data = [int(v, base) for v in cols[5:5 + dlc]]
            at = 5 + dlc
            if (dlc != 8 or len(data) != 8 or cols[at].lower() != "checksum"
                    or cols[at + 1] != "="):
                raise ValueError
            checksum = int(cols[at + 2], base)
            if not (0 <= frame_id <= 0x3F and all(0 <= b <= 0xFF for b in data)
                    and 0 <= checksum <= 0xFF):
                raise ValueError
        except (ValueError, IndexError):
            skipped += 1
            continue
        frames.append((clock, frame_id, data, checksum))
    return AscLog(start, frames, skipped)


# --------------------------------------------------------------- ASC output

def _asc_date(dt):
    ms = dt.microsecond // 1000
    return (f"{dt.strftime('%a %b')} {dt.day} {dt.strftime('%I:%M:%S')}.{ms:03d} "
            f"{dt.strftime('%p').lower()} {dt.year}")


def write_asc(records, out, start=None, untimed_step=0.01):
    """Write records as an ASCII bus log (hex, absolute times) to the text file out.

    Times are seconds after start (seconds since 1970: the start of
    measurement or of the live session), or after the first record when start
    is not given or comes later.  Records without a time are placed
    untimed_step apart, and the log says so.  A header without a response is
    written as a comment.
    """
    times = _times(records, untimed_step)
    timed = all(t is not None for t, _, _ in records)
    first = times[0] if times else 0.0
    if timed and start is not None and start <= first:
        first = start
    start = datetime.fromtimestamp(first if timed else 0.0)
    date = _asc_date(start)
    out.write(f"date {date}\n")
    out.write("base hex  timestamps absolute\n")
    out.write("internal events logged\n")
    if not timed:
        out.write(f"// The source had no times: frames are {untimed_step * 1000:g} ms apart in log order.\n")
    out.write(f"Begin Triggerblock {date}\n")
    out.write("   0.000000 Start of measurement\n")
    for (t_abs, kind, data), t in zip(records, times):
        rel = t - first
        if kind == "frame":
            frame_id = data[2] & 0x3F
            payload = " ".join(f"{b:02x}" for b in data[3:11])
            out.write(f"{rel:11.6f} Li {frame_id:<2x}              Rx     8 {payload}  "
                      f"checksum = {data[11]:02x}\n")
        elif kind == "header":
            extra = "".join(f" {b:02x}" for b in data[3:])
            out.write(f"// {rel:11.6f} header without response: id {data[2] & 0x3F:x}"
                      + (f", then{extra}" if extra else "") + "\n")
    out.write("End TriggerBlock\n")


# -------------------------------------------------------------- pcap output

LINKTYPE_LIN = 212                      # tcpdump.org link-layer header types
_LIN_CLASSIC, _LIN_ENHANCED, _LIN_CHECKSUM_UNKNOWN = 1, 2, 0
_E_NO_SLAVE_RESPONSE, _E_PARITY, _E_CHECKSUM = 0x01, 0x04, 0x08


def lin_pcap_packet(kind, data):
    """One LINKTYPE_LIN packet: the 8-byte metadata header, then the payload.

    Header: format revision 1, 3 reserved bytes, then payload length (high
    nibble), message type 0 = frame (bits 3-2) and checksum type (bits 1-0,
    1 classic, 2 enhanced, 0 unknown or wrong), PID, checksum, error flags.
    An unanswered header has the "no slave response" error, and as payload
    any bytes that followed it before the next header.
    """
    pid = data[2]
    frame_id = pid & 0x3F
    if kind == "header":
        # bytes after the header (a response cut short) go in as the payload
        extra = bytes(data[3:3 + 8])
        return bytes([1, 0, 0, 0, len(extra) << 4, pid, 0, _E_NO_SLAVE_RESPONSE]) + extra
    payload = bytes(data[3:11])
    checksum = data[11]
    expected_checksum, expected_pid = compute_lin_enhanced_checksum(frame_id, list(payload))
    checksum_type = _LIN_CLASSIC if frame_id in (0x3C, 0x3D) else _LIN_ENHANCED
    errors = 0
    if pid != expected_pid:
        errors |= _E_PARITY
    if checksum != expected_checksum:
        errors |= _E_CHECKSUM
        checksum_type = _LIN_CHECKSUM_UNKNOWN
    return bytes([1, 0, 0, 0, (len(payload) << 4) | checksum_type,
                  pid, checksum, errors]) + payload


def write_pcap(records, out, untimed_step=0.01):
    """Write records to the binary file out as a pcap file of link type LIN."""
    out.write(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, LINKTYPE_LIN))
    for (_, kind, data), t in zip(records, _times(records, untimed_step)):
        packet = lin_pcap_packet(kind, data)
        usec_total = int(round(t * 1_000_000))
        sec, usec = divmod(usec_total, 1_000_000)
        out.write(struct.pack("<IIII", sec, usec, len(packet), len(packet)))
        out.write(packet)


def _times(records, untimed_step):
    """The time of each record; records without one follow the previous by untimed_step."""
    times = []
    previous = None
    for t, _, _ in records:
        if t is None:
            t = 0.0 if previous is None else previous + untimed_step
        times.append(t)
        previous = t
    return times


# --------------------------------------------------------------- pcap input

_PCAP_MAGIC = {b"\xd4\xc3\xb2\xa1": ("<", 1e-6), b"\xa1\xb2\xc3\xd4": (">", 1e-6),
               b"\x4d\x3c\xb2\xa1": ("<", 1e-9), b"\xa1\xb2\x3c\x4d": (">", 1e-9)}
_PCAPNG_SHB = b"\x0a\x0d\x0d\x0a"
_E_FRAMING_ERRORS = 0x02 | 0x04 | 0x08 | 0x10 | 0x20


def is_pcap(data):
    """True if data (bytes) starts like a pcap or pcapng file."""
    return data[:4] in _PCAP_MAGIC or data[:4] == _PCAPNG_SHB


class PcapLog:
    """The LIN records of a pcap or pcapng file: records as described at the
    top of this module, the number of LIN event packets (wake-up, sleep), and
    the number of packets that could not be shown (not 8 data bytes)."""

    def __init__(self):
        self.records = []
        self.events = 0
        self.skipped = 0

    def add(self, t, packet):
        if len(packet) < 8:
            self.skipped += 1
            return
        length, message_type = packet[4] >> 4, (packet[4] >> 2) & 3
        pid, checksum, errors = packet[5], packet[6], packet[7]
        payload = list(packet[8:8 + length])
        if message_type != 0:
            self.events += 1
        elif length < 8 and errors & _E_NO_SLAVE_RESPONSE:
            self.records.append((t, "header", [0x00, 0x55, pid, *payload]))
        elif length == 8 and len(payload) == 8:
            self.records.append((t, "frame", [0x00, 0x55, pid, *payload, checksum]))
        else:
            self.skipped += 1


def read_pcap(data):
    """Read a pcap or pcapng file (bytes) of link type LIN (212).

    A frame packet becomes a 12-byte record with the PID and checksum as
    captured, so a wrong checksum stays wrong; a packet with the "no slave
    response" error and fewer than 8 data bytes becomes an unanswered header
    (followed by those bytes, as parse_data_stream gives them).  Raises
    ValueError for another link type or a file that is not pcap.
    """
    log = PcapLog()
    if data[:4] in _PCAP_MAGIC:
        order, unit = _PCAP_MAGIC[data[:4]]
        if len(data) < 24:
            raise ValueError("The pcap file is cut short.")
        linktype = struct.unpack_from(order + "I", data, 20)[0] & 0x0FFFFFFF
        _check_linktype(linktype)
        pos = 24
        while pos + 16 <= len(data):
            sec, frac, incl, _ = struct.unpack_from(order + "IIII", data, pos)
            pos += 16
            log.add(sec + frac * unit, data[pos:pos + incl])
            pos += incl
        return log
    if data[:4] != _PCAPNG_SHB:
        raise ValueError("This is not a pcap or pcapng file.")
    order = "<"
    interfaces = []                     # (link type, seconds per tick) by interface id
    pos = 0
    while pos + 12 <= len(data):
        if data[pos:pos + 4] == _PCAPNG_SHB:
            order = "<" if data[pos + 8:pos + 12] == b"\x4d\x3c\x2b\x1a" else ">"
            interfaces = []
        block_type, length = struct.unpack_from(order + "II", data, pos)
        if length < 12 or pos + length > len(data):
            break
        body = data[pos + 8:pos + length - 4]
        if block_type == 1:             # interface description
            interfaces.append((struct.unpack_from(order + "H", body)[0], _tsresol(body[8:], order)))
        elif block_type == 6:           # enhanced packet
            iface, high, low, incl, _ = struct.unpack_from(order + "IIIII", body)
            linktype, unit = interfaces[iface]
            _check_linktype(linktype)
            log.add(((high << 32) | low) * unit, body[20:20 + incl])
        elif block_type == 3:           # simple packet: no time
            linktype, _ = interfaces[0]
            _check_linktype(linktype)
            log.add(None, body[4:])
        pos += length
    return log


def _check_linktype(linktype):
    if linktype != LINKTYPE_LIN:
        raise ValueError(f"The capture's link type is {linktype}, not LIN ({LINKTYPE_LIN}).")


def _tsresol(options, order):
    """Seconds per timestamp tick from an interface's options (default microseconds)."""
    pos = 0
    while pos + 4 <= len(options):
        code, length = struct.unpack_from(order + "HH", options, pos)
        if code == 0:
            break
        if code == 9 and length >= 1:
            value = options[pos + 4]
            return 2.0 ** -(value & 0x7F) if value & 0x80 else 10.0 ** -value
        pos += 4 + (length + 3) // 4 * 4
    return 1e-6


# --------------------------------------------------- timestamped hex input

_TIMED_LINE = re.compile(r"\d{9,11}(?:\.\d+)?(?:\s+[0-9A-Fa-f]{2})*")
_HEX = {}
for _value in range(256):
    _HEX[f"{_value:02X}"] = _HEX[f"{_value:02x}"] = f"{_value:02X}"


def is_timed_hex(content):
    """True if the log is a timestamped hex capture: lines starting with "#"
    are comments, and every other line is one serial read, "<Unix time in
    seconds> <bytes as spaced hex>".  The first 20 reads are checked."""
    reads = 0
    for line in content.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if not _TIMED_LINE.fullmatch(line):
            return False
        reads += 1
        if reads == 20:
            break
    return reads > 0


class TimedHexLog:
    """A timestamped hex capture split into records.

    chunks   as parse_data_stream gives them ("frame", "header", "garbage")
    times    each chunk's time: the time of the read that brought its last byte
    start    the time of the first read (seconds since 1970), or 0.0
    reads, connections   counts; dropped: bytes of a record cut off at the end
             of a connection or of the capture
    """

    def __init__(self):
        self.chunks = []
        self.times = []
        self.start = 0.0
        self.reads = 0
        self.connections = 0
        self.dropped = 0


def read_timed_hex(content):
    """Read a timestamped hex capture (see is_timed_hex).

    A comment line "# connection <id>" starts a new monitor connection: bytes
    left over from the previous one are dropped instead of being joined to
    the next connection's first bytes.  A read holds whatever arrived since
    the previous one, often several frames, so frames in one read share its
    time; times are as fine as the reads are frequent.
    """
    log = TimedHexLog()
    tokens, ends, stamps = [], [], []

    def flush():
        if tokens:
            chunks, rest = parse_data_stream(tokens)
            pos, read = 0, 0
            for chunk in chunks:
                pos += len(chunk[1])
                while ends[read] < pos:
                    read += 1
                log.chunks.append(chunk)
                log.times.append(stamps[read])
            log.dropped += len(rest)
        tokens.clear()
        ends.clear()
        stamps.clear()

    for line in content.splitlines():
        cols = line.split()
        if not cols:
            continue
        if cols[0].startswith("#"):
            words = " ".join(cols).lstrip("#").split()
            if words[:1] == ["connection"]:
                flush()
                log.connections += 1
            continue
        try:
            t = float(cols[0])
        except ValueError:
            continue
        if log.reads == 0:
            log.start = t
        log.reads += 1
        tokens.extend(_HEX[c] for c in cols[1:] if c in _HEX)
        ends.append(len(tokens))
        stamps.append(t)
    flush()
    return log
