# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
import re
import zlib
from datetime import datetime, timedelta

import globals

def format_frame(fno):
    """
    Formats the display for a frame number.
    If frame_time_toggle is active, it shows the elapsed time since the
    start of the live data session. Otherwise, it shows the frame number.
    """
    if not isinstance(fno, int) or fno <= 0:
        return ""

    if not globals.frame_time_active:
        # Toggle is OFF, show frame number as before
        return f"(Frame: {fno})"
    else:
        # Toggle is ON, show time since the timer started.
        try:
            # The frame's time, looked up directly (a scan of every frame of
            # its type made each call slower as a live session grew)
            current_ts = globals.frame_time_by_number.get(fno)

            # If found the frame's timestamp and the session start time is valid
            if current_ts is not None:
                time_diff = current_ts - globals.live_data_start_time

                # Handle negative time if the new zero point is after this frame
                prefix = "-" if time_diff < 0 else ""
                time_diff = abs(time_diff)

                # Format the time to build up (d, h, m, s)
                if time_diff >= 86400:  # Days
                    days, rem = divmod(time_diff, 86400)
                    hours, rem = divmod(rem, 3600)
                    minutes, seconds = divmod(rem, 60)
                    return f"({prefix}{int(days)}d {int(hours):02d}h {int(minutes):02d}m {int(seconds):02d}s)"
                elif time_diff >= 3600:  # Hours
                    hours, rem = divmod(time_diff, 3600)
                    minutes, seconds = divmod(rem, 60)
                    return f"({prefix}{int(hours):02d}h {int(minutes):02d}m {int(seconds):02d}s)"
                elif time_diff >= 60:  # Minutes
                    minutes, seconds = divmod(time_diff, 60)
                    return f"({prefix}{int(minutes):02d}m {seconds:06.3f}s)"
                else:  # Seconds
                    return f"({prefix}{time_diff:.3f}s)"
            else:
                return "(--s)"

        except (IndexError, TypeError):
            return "(--s)"

def format_id_status(byte_val, device_type):
    """
    Formats the display for EvIDStatus and SeIDStatus values.
    """
    remote_type = "SE" if device_type == "EV" else "EV"
    if byte_val == 0:
        return f"ID Not Ready"
    elif byte_val == 1:
        return '<span style="color:Brown;">ID Incomplete</span>'
    elif byte_val == 2:
        return '<span style="color:Green;">ID Complete</span>'
    elif byte_val == 3:
        return '<span style="color:Green;">Data</span>'
    elif byte_val == 254:
        return '<span style="color:red;">Error</span>'
    elif byte_val == 255:
        return '<span style="color:#cfcfcf;">N/A</span>'
    else:
        return f"Reserved ({byte_val})"



def format_crc_status(byte_val, device_type):
    """
    Formats the display for EvCrcStatus and SeCrcStatus values based on the table
    from J3068/1, Tables 6.1.10 and 6.1.63.
    """
    remote_type = "SE" if device_type == "EV" else "EV"
    status_map = {
        0x00: f"Not sent by {device_type} No check {remote_type} CRC",
        0x01: f"CRC not transmitted {device_type} Data and CRC from last {remote_type} cycle match",
        0x0E: f"CRC not transmitted {device_type} Data and CRC from last {remote_type} cycle do not match",
        0x0F: f"CRC not transmitted {device_type}, {device_type} no complete cycle from {remote_type} in this stage",
        0x10: f"CRC is transmitted {device_type}, {device_type} does not check {remote_type} CRC",
        0x11: f"CRC is transmitted by {device_type}, Data and CRC from last {remote_type} cycle match",
        0x1E: f"CRC is transmitted by {device_type}, Data and CRC from last {remote_type} cycle do not match",
        0x1F: f"CRC is transmitted by {device_type}, {device_type} has not yet received a complete cycle from the {remote_type} in this stage",
    }
    return status_map.get(byte_val, f"Reserved ({byte_val})")

def format_Num_Prop_Pages(byte_val, device_type):
    """
        Formats the display for EvNumPropPages and SeNumPropPages values based on the table
        from J3068/1
        """
    remote_type = "SE" if device_type == "EV" else "EV"
    if 0 <= byte_val <=250:
        return f"{byte_val} proprietary pages"

    elif byte_val == 254:
        return '<span style="color:red;">Error</span>'
    elif byte_val == 255:
        return '<span style="color:#cfcfcf;">No Transmission</span>'
    else:
        return f"Reserved ({byte_val})"




def format_selected_version(byte_val):
    """xxSelectedVersion: any value 0-254 may be selected; FF is Not Available
    (base document 8.3.15, 8.3.29).  254 used to be shown as an error."""
    if byte_val == 255:
        return '<span style="color:#cfcfcf;">N/A</span>'
    else:
        return str(byte_val)


def format_amp_value(byte_val):
    """Base-frame currents (base document 8.3.6, 8.3.9, 8.3.12, 8.3.13, 8.3.21,
    8.3.26): 0-250 A at 1 A per bit, 251-254 Reserved, FF Not Available.  There
    is no Error value; 254 used to be shown as an error and 251-253 as amps."""
    if byte_val == 255:
        return '<span style="color:#cfcfcf;">N/A</span>'
    elif byte_val > 250:
        return f'<span style="color:#cfcfcf;">Reserved ({byte_val})</span>'
    else:
        return f"{byte_val}A"


def format_voltage_value(voltage_float):
    """Base-frame voltages, passed in volts (raw / 10).  Base document 8.3.7,
    8.3.8, 8.3.10, 8.3.11, 8.3.27, 8.3.28: 0-10000 at 0.1 V per bit (0-1000.0 V)
    and FFFF Not Available.  254.0 V and 255.0 V are ordinary values; they used
    to be shown as "error" and "N/A"."""
    raw = int(round(voltage_float * 10))
    if raw == 0xFFFF:
        return '<span style="color:#cfcfcf;">N/A</span>'
    elif raw > 10000:
        return f'<span style="color:#cfcfcf;">Reserved (0x{raw:04X})</span>'
    else:
        return f"{voltage_float:.1f}V"


def compute_lin_enhanced_checksum(frame_id, databytes):
    """
    Returns (checksum, protected_id) for a frame.

    The checksum adds the bytes with carry -- a sum above 0xFF wraps by
    subtracting 0xFF -- and inverts the result (LIN 2.2A clause 2.3.1.5).
    Frames 0-59 use the enhanced checksum, which includes the protected id;
    the diagnostic frames 60 and 61 (go-to-sleep among them) use the classic
    checksum over the data only.  A plain "% 255" is not the same: it turns a
    sum of exactly 0xFF into 0, so the checksum came out 0xFF where the
    sender sends 0x00, and good frames were reported invalid.
    """
    id_bits = [(frame_id >> i) & 0x01 for i in range(6)]
    p0 = id_bits[0] ^ id_bits[1] ^ id_bits[2] ^ id_bits[4]
    p1_xor = id_bits[1] ^ id_bits[3] ^ id_bits[4] ^ id_bits[5]
    p1 = 0 if p1_xor == 1 else 1
    protected_id = (p1 << 7) | (p0 << 6) | (frame_id & 0x3F)

    checksum = 0 if (frame_id & 0x3F) in (0x3C, 0x3D) else protected_id
    for b in databytes:
        checksum += b
        if checksum > 0xFF:
            checksum -= 0xFF
    checksum = (~checksum) & 0xFF
    return checksum, protected_id


def guess_format(file_content):
    lines = file_content.splitlines()
    lines = [l for l in lines if l.strip()]
    if not lines:
        return False
    first_line = lines[0]
    if " " in first_line:
        return True
    return False


# Each of the 256 byte values as one shared upper-case string: a long log
# then costs a list slot per byte instead of a new string per byte.
_HEX_BYTE = {}
for _value in range(256):
    for _text in {f"{_value:02X}", f"{_value:02x}", f"{_value:02X}".capitalize(), f"{_value:02x}".capitalize(),
                  f"{_value:02X}"[0].lower() + f"{_value:02X}"[1]}:
        _HEX_BYTE[_text] = f"{_value:02X}"


def parse_hex_data(hex_data, is_spaced):
    if is_spaced:
        lookup = _HEX_BYTE.get
        byte_list = [b for b in map(lookup, hex_data.split()) if b is not None]
    else:
        cleaned = re.sub(r'[^0-9A-Fa-f]', '', hex_data).upper()
        byte_list = [_HEX_BYTE[cleaned[i:i + 2]] for i in range(0, len(cleaned) - 1, 2)]
    return byte_list


def _is_header(buf, i):
    return buf[i] in ("00", "80") and buf[i + 1] == "55"


def _frame_checks(frame):
    """True if a 12-byte record has a correct PID and checksum."""
    try:
        b = [int(x, 16) for x in frame]
    except ValueError:
        return False
    checksum, pid = compute_lin_enhanced_checksum(b[2] & 0x3F, b[3:11])
    return pid == b[2] and checksum == b[11]


def parse_data_stream(byte_list, is_live_data=False):
    """
    Splits a list of hex byte strings into LIN records: ('frame', 12 bytes) for
    break, sync, PID, 8 data bytes and checksum; ('header', bytes) for a header
    that no node answered (the next header follows it at once, as on a real bus);
    ('garbage', bytes) for anything before a header.  Returns (chunks, the bytes
    after the last complete record).

    A 12-byte record that fails its PID or checksum and has another header inside
    it is an unanswered header followed by the next record; a valid record is never
    split, even when its data contain 00 55.  The list is walked with an index, so
    the time grows linearly with the size of the log.
    """
    chunks = []
    buf = list(byte_list)
    n = len(buf)
    pos = 0
    FULL_FRAME_LENGTH = 12

    while True:
        start = next((i for i in range(pos, n - 1) if _is_header(buf, i)), -1)
        if start == -1:
            break
        if start > pos:
            chunks.append(('garbage', buf[pos:start]))
        pos = start
        if n - pos < FULL_FRAME_LENGTH:
            break
        frame = buf[pos:pos + FULL_FRAME_LENGTH]
        if not _frame_checks(frame):
            next_header = next((k for k in range(3, FULL_FRAME_LENGTH - 1) if _is_header(buf, pos + k)), None)
            if next_header is not None:
                chunks.append(('header', buf[pos:pos + next_header]))
                pos += next_header
                continue
        chunks.append(('frame', frame))
        pos += FULL_FRAME_LENGTH

    return chunks, buf[pos:]


def evaluate_protocol_version(versions, version_name_map):
    """
    versions: list of possible protocol versions (ints or None)
    version_name_map: dict mapping version -> name
    returns: (chosen_version, chosen_name, color_code)
    """
    # Filter out invalid (None) versions
    valid_versions = [v for v in versions if v is not None]

    # Edge case: if no valid versions, we might treat it as 'unknown'
    if not valid_versions:
        return (None, "No valid version", "red")

    # Check if all valid versions match
    all_match = all(v == valid_versions[0] for v in valid_versions)

    if all_match:
        # All valid versions match
        chosen_version = valid_versions[0]
        chosen_name = version_name_map.get(chosen_version, "Unknown")

        # If # of valid == total #, color is green; else brown
        if len(valid_versions) == len(versions):
            color = "green"
        else:
            color = "brown"

        return (chosen_version, chosen_name, color)
    else:
        from collections import Counter
        counter = Counter(valid_versions)
        most_common_version, _ = counter.most_common(1)[0]

        chosen_version = most_common_version
        chosen_name = version_name_map.get(chosen_version, "Unknown")
        color = "red"  # any mismatch yields red

        return (chosen_version, chosen_name, color)


def determine_protocol_version(
    se_status_ver,
    se_status_init,
    se_status_op,
    se_selected_version,
):
    try:
        version = int(se_selected_version)
    except (TypeError, ValueError):
        return "N/A"

    name = globals.protocol_version_names.get(version, "")

    if version == 255:
        return "N/A"

    return f"{version} ({name})" if name else str(version)


def format_j3072_status(byte_val, device_type):
    """
    Formats the display for EvJ3072Status and SeJ3072Status values.
    """
    status_map = {
        0x00: "CERT NOT READY",
        0x01: '<span style="color:Brown;">CERT INCOMPLETE</span>',
        0x02: '<span style="color:Green;">CERT COMPLETE</span>',
        0x03: '<span style="color:Green;">SUNSPEC</span>',
        0xFE: '<span style="color:red;">Error</span>',
        0xFF: '<span style="color:#cfcfcf;">N/A</span>',
    }
    return status_map.get(byte_val, f"Reserved ({byte_val})")


def format_j3072_crc_status(byte_val, device_type):
    """
    Formats the display for EvJ3072CrcStatus and SeJ3072CrcStatus values.
    """
    remote_type = "SE" if device_type == "EV" else "EV"
    status_map = {
        0x00: f"Not sent by {device_type}; No check {remote_type} CRC",
        0x01: f"Not sent by {device_type}; Last {remote_type} CRC OK",
        0x0E: f"Not sent by {device_type}; Last {remote_type} CRC FAIL",
        0x0F: f"Not sent by {device_type}; No complete cycle from {remote_type}",
        0x10: f"Sent by {device_type}; No check {remote_type} CRC",
        0x11: f"Sent by {device_type}; Last {remote_type} CRC OK",
        0x1E: f"Sent by {device_type}; Last {remote_type} CRC FAIL",
        0x1F: f"Sent by {device_type}; No complete cycle from {remote_type}",
    }
    return status_map.get(byte_val, f"Reserved ({byte_val})")


def crc_check(page_crc_value, stored_pages_bytes):
    """
    Computes the CRC-32 of the stored ID-stage pages and compares it with the
    value from the CRC page.  Returns (is_match, computed_crc).

    This is the common CRC-32 (reflected polynomial 0xEDB88320, initial value
    and final XOR 0xFFFFFFFF), the one that confirmed the EvID and SeID CRC in
    SAE J3068/1.  It was taken from the third-party `crc` package, which the
    README never listed, so every CRC page failed with "No module named
    'crc'".  zlib.crc32 in the standard library computes the same value.
    """
    computed_crc = zlib.crc32(bytes(stored_pages_bytes)) & 0xFFFFFFFF

    is_match = (page_crc_value == computed_crc)

    return is_match, computed_crc


def format_j3072_time(byte_vals):
    """
    56-bit certification-stage time (J3068/2 7.3.2, 7.3.16, 7.3.49): 1 s per
    bit from midnight, 1 January 1970, least significant byte first; FExx...
    is Error and FFFF... Not Available.  These used to be joined as text.  The
    reference sends ASCII placeholders here; such a value is not a calendar
    date and is shown as a number with the bytes as text.
    """
    raw = bytes(byte_vals[:7])
    value = int.from_bytes(raw, "little")
    top = value >> 48
    if top == 0xFF:
        return "N/A"
    if top == 0xFE:
        return "Error"
    if top >= 0xFB:
        return f"Reserved 0x{value:014X}"
    try:
        when = datetime(1970, 1, 1) + timedelta(seconds=value)
        return f"{when:%Y-%m-%d %H:%M:%S} ({value} s since 1970-01-01)"
    except OverflowError:
        text = raw.decode("ascii") if all(32 <= b < 127 for b in raw) else None
        return f"{value} s, not a calendar date" + (f" (as text: '{text}')" if text else "")


def modbus_crc16(data):
    """Modbus RTU CRC-16 (polynomial 0xA001 reflected, initial value 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


class ModbusTunnel:
    """
    Reassembles the Modbus messages one side sends through the J3072 frames in
    the SunSpec stage (J3068/2 11.1.1.4, 11.1.1.5): a message starts on page 97
    and continues on the following pages, 7 bytes per page, up to page 133.
    Only the last fragment is padded with FF, and the message length is not
    sent (11.2), so trailing FF bytes are removed and the Modbus CRC-16 decides
    how many of them belong to the message (a CRC can end in FF).  FF bytes
    inside a message are data and are kept.
    """
    FIRST_PAGE, LAST_PAGE = 97, 133

    def __init__(self):
        self.messages = []
        self._current = None
        self._next_page = None
        self._broken = False
        self._last_frame = None

    def feed(self, databytes):
        """Take one J3072 frame (page byte + 7 data bytes); returns True if it was a tunnel page."""
        page = databytes[0]
        if not self.FIRST_PAGE <= page <= self.LAST_PAGE:
            return False
        frame = tuple(databytes[:8])
        if frame == self._last_frame:
            return True                     # the same page polled again before the sender moved on
        self._last_frame = frame
        if page == self.FIRST_PAGE:
            self._finish()
            self._current, self._next_page, self._broken = list(databytes[1:8]), page + 1, False
        elif self._current is not None and page == self._next_page and not self._broken:
            self._current.extend(databytes[1:8])
            self._next_page += 1
        elif self._current is not None:
            self._broken = True             # a page is missing or out of order
        return True

    def _finish(self):
        if self._current is not None:
            self.messages.append(self._format(self._current, self._broken, done=True))
        self._current = None

    @staticmethod
    def _format(raw, broken, done):
        core = list(raw)
        while core and core[-1] == 0xFF:
            core.pop()
        message, note = core, ""
        if broken:
            note = "  (incomplete: a page is missing)"
        else:
            for length in range(len(core), len(raw) + 1):
                body = raw[:length]
                if length >= 4 and modbus_crc16(body[:-2]) == body[-2] | (body[-1] << 8):
                    message, note = body, "  (CRC OK)"
                    break
            else:
                note = "  (no valid Modbus CRC)" if done else "  (in progress)"
        return " ".join(f"{b:02X}" for b in message) + note

    def text(self):
        lines = list(self.messages)
        if self._current is not None:
            lines.append(self._format(self._current, self._broken, done=False))
        return "\n".join(lines)

