# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""Compact per-frame storage, so a log of hundreds of thousands of frames fits in memory.

LogStore     the decoded log, as compressed blocks of lines instead of a Qt text
             document (which used about 700 bytes per line)
StateHistory the decoded state at any frame, kept as each field's changes
             instead of a snapshot per frame
FrameFlags   frame number -> True/False (frame validity) in one byte per frame
FrameTimes   frame number -> time, eight bytes per frame
TimedFrames  (frame number, time) pairs of one frame type, in two arrays
FrameRecords the frames as received (time, kind, bytes), for export

Every class here is plain Python apart from Qt.mightBeRichText, so it can be
tested without a window.
"""
import html
import re
import zlib
from array import array
from bisect import bisect_right
from collections.abc import Mapping, MutableMapping

from PyQt5.QtCore import Qt

# ----------------------------------------------------------------- the log


def keep_indent(text):
    """A line holding a coloured value is read as HTML, which drops its leading
    spaces; keep them, as real spaces, so the line lines up with its frame."""
    if isinstance(text, str) and Qt.mightBeRichText(text):
        body = text.lstrip(" ")
        indent = len(text) - len(body)
        if indent:
            return f'<span style="white-space:pre">{" " * indent}</span>{body}'
    return text


_PRE_INDENT = re.compile(r'<span style="white-space:pre">( *)</span>')
_BREAK = re.compile(r"<br\s*/?>", re.I)
_TAG = re.compile(r"<[^>]*>")
_SPACES = re.compile(r"[ \t\r\n\f]+")


def html_to_plain(line):
    """The text a Qt text document shows for one line of the log's HTML.

    Tags are dropped, runs of white space become one space (none at the start
    of a line, one kept at the end, as Qt does), entities are decoded and
    non-breaking spaces read as spaces; the indent kept by keep_indent stays
    as it is.  tests/test_frame_store.py
    checks this against Qt for every HTML line the test logs produce.
    """
    indent = ""
    match = _PRE_INDENT.match(line)
    if match:
        indent = match.group(1)
        line = line[match.end():]
    parts = []
    for number, piece in enumerate(_BREAK.split(line)):
        text = _SPACES.sub(" ", _TAG.sub("", piece))
        if number or not indent:            # after the kept indent, a space is not at a line start
            text = text.lstrip(" ")
        parts.append(html.unescape(text).replace("\xa0", " "))
    return indent + "\n".join(parts)


class LogStore:
    """The decoded log: lines appended as with QTextEdit.append, read back by
    line number.

    Each line is kept twice, as given (HTML or plain text, for showing it) and
    as plain text (for searching, copying and saving).  Lines are packed into
    compressed blocks of BLOCK lines; the newest, unfinished block stays
    uncompressed.  The text of a log compresses about 15 to 1, so the 19
    million lines of a 770,000-frame capture take some 100 MB instead of
    several GB.
    """

    BLOCK = 2048
    CACHE = 8

    def __init__(self):
        self.clear()

    def clear(self):
        self._blocks = []                # (compressed shown text, compressed plain text)
        self._tail_shown = []
        self._tail_plain = []
        self._cache = {}                 # block index -> (shown lines, plain lines)
        self.count = 0
        self.longest = 0                 # characters in the longest plain line
        # changes whenever lines are added or cleared (never back to an earlier value)
        self.version = getattr(self, "version", 0) + 1

    # -- writing
    def append(self, text):
        """Add text as QTextEdit.append would: one line if it is HTML, else one
        line per newline-separated part."""
        if text is None:
            text = ""
        text = str(text)
        if Qt.mightBeRichText(text):
            shown = keep_indent(text).replace("\n", " ")
            self._add(shown, html_to_plain(shown))
        else:
            for part in text.split("\n"):
                self._add(part, part)
        self.version += 1

    def _add(self, shown, plain):
        self._tail_shown.append(shown)
        self._tail_plain.append(plain)
        self.count += 1
        if len(plain) > self.longest:
            self.longest = len(plain)
        if len(self._tail_shown) == self.BLOCK:
            self._blocks.append((_pack(self._tail_shown), _pack(self._tail_plain)))
            self._tail_shown = []
            self._tail_plain = []

    # -- reading
    def _block(self, index):
        if index == len(self._blocks):
            return self._tail_shown, self._tail_plain
        lines = self._cache.get(index)
        if lines is None:
            shown, plain = self._blocks[index]
            lines = (_unpack(shown), _unpack(plain))
            if len(self._cache) >= self.CACHE:
                self._cache.pop(next(iter(self._cache)))
            self._cache[index] = lines
        return lines

    def line(self, number):
        """(shown text, plain text) of line number (0-based)."""
        if not 0 <= number < self.count:
            raise IndexError(number)
        shown, plain = self._block(number // self.BLOCK)
        return shown[number % self.BLOCK], plain[number % self.BLOCK]

    def plain_lines(self, first=0, last=None):
        """The plain text of lines first .. last-1, in order."""
        last = self.count if last is None else min(last, self.count)
        number = max(first, 0)
        while number < last:
            index = number // self.BLOCK
            _, plain = self._block(index)
            start = number - index * self.BLOCK
            stop = min(len(plain), last - index * self.BLOCK)
            yield from plain[start:stop]
            number = index * self.BLOCK + stop

    def toPlainText(self):
        return "\n".join(self.plain_lines())

    def write_plain(self, out):
        """Write the plain text to a text file without building it as one string."""
        for number, text in enumerate(self.plain_lines()):
            if number:
                out.write("\n")
            out.write(text)

    def search(self, text):
        """Every occurrence of text, ignoring case: (line numbers, character
        offsets in the plain line), as two arrays in log order."""
        lines, offsets = array("I"), array("I")
        needle = text.lower()
        if not needle:
            return lines, offsets
        for index in range(len(self._blocks) + 1):
            if index < len(self._blocks):           # not through the cache, which serves the view
                joined = zlib.decompress(self._blocks[index][1]).decode("utf-8").lower()
            else:
                joined = "\n".join(self._tail_plain).lower()
            base = index * self.BLOCK
            line, line_start = 0, 0
            pos = joined.find(needle)
            while pos != -1:
                newline = joined.rfind("\n", line_start, pos)
                if newline != -1:
                    line += joined.count("\n", line_start, newline + 1)
                    line_start = newline + 1
                lines.append(base + line)
                offsets.append(pos - line_start)
                pos = joined.find(needle, pos + max(len(needle), 1))
        return lines, offsets

    def memory(self):
        """Bytes held by the compressed blocks (an estimate, for tests and the README)."""
        return sum(len(a) + len(b) for a, b in self._blocks)


def _pack(lines):
    return zlib.compress("\n".join(lines).encode("utf-8"), 6)


def _unpack(data):
    return zlib.decompress(data).decode("utf-8").split("\n")


# ------------------------------------------------------- decoded-state history

class StateHistory:
    """The decoded state (one of init, op, ver) at every valid frame.

    The live state is a dict of key -> (value, frame the value came from).
    Rather than a copy of it per frame, each key keeps its changes: the frame
    numbers in an array and the values in a list, with equal values shared.
    The state at a frame is rebuilt on demand by StateAt.  `frames` lists the
    frames whose state the panels may show (the valid frames).
    """

    def __init__(self, current):
        self.current = current
        self.reset()

    def reset(self):
        self.current.clear()
        self.changes = {}                # key -> (array of frames, list of values)
        self.frames = array("I")
        self._shared = {}

    def set(self, key, value, frame):
        self.current[key] = (value, frame)
        try:
            value = self._shared.setdefault(value, value)
        except TypeError:                # unhashable: kept as it is
            pass
        history = self.changes.get(key)
        if history is None:
            history = self.changes[key] = (array("I"), [])
        frames, values = history
        if frames and frames[-1] == frame:
            values[-1] = value
        else:
            frames.append(frame)
            values.append(value)

    def take(self, frame):
        """Record that the state after decoding frame may be shown."""
        if not self.frames or self.frames[-1] < frame:
            self.frames.append(frame)

    def upto(self, selected_frame):
        """[(frame, state)] for the last recorded frame at or before
        selected_frame, or [] when there is none.

        The panels search a timeline backwards for the first entry with
        frame <= selected_frame (and sometimes with a given key).  Keys are
        never removed from the state, so that first entry is always the last
        one at or before selected_frame, or none: one entry is all they need,
        and a panel costs the same at frame 1 as at frame 700,000.
        """
        index = bisect_right(self.frames, selected_frame)
        if index == 0:
            return []
        frame = self.frames[index - 1]
        return [(frame, StateAt(self.changes, frame))]


class StateAt(Mapping):
    """The state as it was after decoding a given frame (read-only)."""

    __slots__ = ("_changes", "_frame")

    def __init__(self, changes, frame):
        self._changes = changes
        self._frame = frame

    def __getitem__(self, key):
        frames, values = self._changes[key]
        index = bisect_right(frames, self._frame)
        if index == 0:
            raise KeyError(key)
        return values[index - 1], frames[index - 1]

    def __contains__(self, key):
        history = self._changes.get(key)
        return history is not None and history[0][0] <= self._frame

    def __iter__(self):
        frame = self._frame
        return (key for key, (frames, _) in list(self._changes.items()) if frames[0] <= frame)

    def __len__(self):
        return sum(1 for _ in self)

    def __repr__(self):
        return f"StateAt(frame {self._frame}, {dict(self)!r})"


# ---------------------------------------------------------- per-frame flags

class FrameFlags(MutableMapping):
    """frame number -> True or False, one byte per frame (0 means not set)."""

    def __init__(self):
        self._flags = bytearray()
        self._count = 0

    def __setitem__(self, frame, value):
        if frame < 0:
            raise KeyError(frame)
        if frame >= len(self._flags):
            self._flags.extend(bytes(frame + 1 - len(self._flags) + 1024))
        if not self._flags[frame]:
            self._count += 1
        self._flags[frame] = 2 if value else 1

    def __getitem__(self, frame):
        if isinstance(frame, int) and 0 <= frame < len(self._flags) and self._flags[frame]:
            return self._flags[frame] == 2
        raise KeyError(frame)

    def __delitem__(self, frame):
        self[frame]
        self._flags[frame] = 0
        self._count -= 1

    def __iter__(self):
        flags = self._flags
        return (frame for frame in range(len(flags)) if flags[frame])

    def __len__(self):
        return self._count

    def clear(self):
        self._flags = bytearray()
        self._count = 0

    def __repr__(self):
        return f"FrameFlags({dict(self)!r})"


# ------------------------------------------------------------- frame times

class FrameTimes(MutableMapping):
    """frame number -> time (seconds since 1970), in an array of doubles."""

    def __init__(self):
        self.clear()

    def clear(self):
        self._times = array("d")
        self._count = 0

    def __setitem__(self, frame, t):
        if frame < 0:
            raise KeyError(frame)
        if frame >= len(self._times):
            self._times.extend([_NAN] * (frame + 1 - len(self._times) + 1024))
        if self._times[frame] != self._times[frame]:
            self._count += 1
        self._times[frame] = t

    def __getitem__(self, frame):
        if isinstance(frame, int) and 0 <= frame < len(self._times):
            t = self._times[frame]
            if t == t:
                return t
        raise KeyError(frame)

    def __delitem__(self, frame):
        self[frame]
        self._times[frame] = _NAN
        self._count -= 1

    def __iter__(self):
        times = self._times
        return (frame for frame in range(len(times)) if times[frame] == times[frame])

    def __len__(self):
        return self._count


_NAN = float("nan")


class TimedFrames:
    """The (frame number, time) pairs of one frame type, in frame order: a
    sequence of tuples, as bisect and slicing expect, held in two arrays."""

    def __init__(self, pairs=()):
        self._frames = array("I")
        self._times = array("d")
        for pair in pairs:
            self.append(pair)

    def append(self, pair):
        frame, t = pair
        self._frames.append(frame)
        self._times.append(t)

    def __len__(self):
        return len(self._frames)

    def __getitem__(self, index):
        if isinstance(index, slice):
            return list(zip(self._frames[index], self._times[index]))
        return self._frames[index], self._times[index]

    def __iter__(self):
        return zip(self._frames, self._times)

    def __eq__(self, other):
        return list(self) == list(other)

    def __repr__(self):
        return f"TimedFrames({list(self)!r})"


# ------------------------------------------------------- frames as received

class FrameRecords:
    """(time or None, "frame" | "header", bytes) for each record received, packed:
    times in an array of doubles, kinds in a bytearray, and the bytes end to end."""

    _KINDS = ("frame", "header")

    def __init__(self):
        self.clear()

    def clear(self):
        self._times = array("d")
        self._kinds = bytearray()
        self._data = bytearray()
        self._ends = array("I")

    def append(self, record):
        t, kind, data = record
        self._times.append(float("nan") if t is None else t)
        self._kinds.append(self._KINDS.index(kind))
        self._data.extend(data)
        self._ends.append(len(self._data))

    def __len__(self):
        return len(self._kinds)

    def __getitem__(self, index):
        if index < 0:
            index += len(self)
        if not 0 <= index < len(self):
            raise IndexError(index)
        t = self._times[index]
        start = self._ends[index - 1] if index else 0
        return (None if t != t else t, self._KINDS[self._kinds[index]],
                bytes(self._data[start:self._ends[index]]))

    def __iter__(self):
        return (self[index] for index in range(len(self)))

    def __bool__(self):
        return len(self) > 0
