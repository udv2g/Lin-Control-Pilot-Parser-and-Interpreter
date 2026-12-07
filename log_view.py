# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""A read-only view of a LogStore that draws only the lines on screen.

A QTextEdit lays out and keeps every line it holds; this view asks the store
for the few dozen lines in the window each time it paints, so a log of
millions of lines opens at once and costs no memory beyond the store.  Lines
keep their colours (HTML lines are drawn as rich text).  Lines are selected
whole, with the mouse or Ctrl+A, and copied with Ctrl+C; search results are
highlighted in yellow, the current one in light blue.
"""
from bisect import bisect_left, bisect_right

from PyQt5.QtCore import QRectF, Qt, QTimer
from PyQt5.QtGui import QColor, QFontMetrics, QKeySequence, QPainter, QPalette, QTextDocument
from PyQt5.QtWidgets import QAbstractScrollArea, QApplication, QMenu

MATCH = QColor(Qt.yellow)
CURRENT_MATCH = QColor(135, 206, 250)
SELECTED = QColor(222, 222, 222)


class LogView(QAbstractScrollArea):

    def __init__(self, store, parent=None):
        super().__init__(parent)
        self.store = store
        self.matches = ([], [])          # line numbers, offsets in the plain line
        self.match_length = 0
        self.current_match = -1
        self.selection = None            # (first line, last line), inclusive
        self._anchor = None
        self._known = (None, -1)
        self._count = 0
        self.setFocusPolicy(Qt.StrongFocus)
        self.viewport().setBackgroundRole(QPalette.Base)
        self.viewport().setAutoFillBackground(True)
        self.verticalScrollBar().valueChanged.connect(self.viewport().update)
        self.horizontalScrollBar().valueChanged.connect(self.viewport().update)
        # The store does not signal; while the view is shown it looks for new lines.
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.sync)
        self._timer.start(200)
        self.sync()

    # -- geometry
    def line_height(self):
        return QFontMetrics(self.font()).lineSpacing() + 1

    def visible_lines(self):
        return max(1, self.viewport().height() // self.line_height())

    def top_line(self):
        return self.verticalScrollBar().value()

    def sync(self):
        """Fit the scroll bars to the store, following the end of the log when
        the view was at the end (as a live log is watched)."""
        if not self.isVisible() and self._known[0] is not None:
            return
        key = (id(self.store), self.store.version)
        if key == self._known:
            return
        bar = self.verticalScrollBar()
        at_end = bar.value() >= bar.maximum()
        cleared = self.store.count < self._count
        self._count = self.store.count
        bar.setRange(0, max(0, self.store.count - self.visible_lines()))
        bar.setPageStep(self.visible_lines())
        bar.setSingleStep(3)
        if at_end and not cleared:
            bar.setValue(bar.maximum())
        if cleared:
            self.selection = None
        width = QFontMetrics(self.font()).averageCharWidth() * (self.store.longest + 4)
        hbar = self.horizontalScrollBar()
        hbar.setRange(0, max(0, width - self.viewport().width()))
        hbar.setPageStep(self.viewport().width())
        hbar.setSingleStep(20)
        self._known = key
        self.viewport().update()

    def showEvent(self, event):
        super().showEvent(event)
        self._known = (None, -1)
        self.sync()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._known = (None, -1)
        self.sync()

    # -- drawing
    def paintEvent(self, _event):
        painter = QPainter(self.viewport())
        height = self.line_height()
        metrics = QFontMetrics(self.font())
        left = 4 - self.horizontalScrollBar().value()
        top = self.top_line()
        last = min(self.store.count, top + self.visible_lines() + 1)
        lines, offsets = self.matches
        first_match = bisect_left(lines, top)
        width = self.viewport().width()
        for number in range(top, last):
            y = (number - top) * height
            shown, plain = self.store.line(number)
            if self.selection and self.selection[0] <= number <= self.selection[1]:
                painter.fillRect(0, y, width, height, SELECTED)
            rich = Qt.mightBeRichText(shown)
            document = None
            if rich:
                document = QTextDocument()
                document.setDefaultFont(self.font())
                document.setDocumentMargin(0)
                document.setHtml(shown)
                document.size()                  # lays the line out, for the highlight positions
            # highlights behind the text
            index = first_match
            while index < len(lines) and lines[index] == number:
                x0 = self._x_at(document, metrics, plain, offsets[index])
                x1 = self._x_at(document, metrics, plain, offsets[index] + self.match_length)
                colour = CURRENT_MATCH if index == self.current_match else MATCH
                painter.fillRect(QRectF(left + x0, y, max(x1 - x0, 2), height), colour)
                index += 1
            first_match = index
            if rich:
                painter.save()
                painter.translate(left, y)
                document.drawContents(painter)
                painter.restore()
            else:
                painter.setPen(self.palette().color(QPalette.Text))
                painter.drawText(left, y + metrics.ascent(), shown)
        painter.end()

    @staticmethod
    def _x_at(document, metrics, plain, offset):
        if document is None:
            return metrics.horizontalAdvance(plain[:offset])
        layout = document.firstBlock().layout()
        if layout.lineCount() == 0:
            return 0
        return layout.lineAt(0).cursorToX(min(offset, document.firstBlock().length() - 1))[0]

    # -- moving
    def scroll_to_line(self, number, centre=True):
        bar = self.verticalScrollBar()
        target = number - (self.visible_lines() // 2 if centre else 0)
        bar.setValue(max(bar.minimum(), min(target, bar.maximum())))
        # bring a far-right match into view
        if 0 <= self.current_match < len(self.matches[0]):
            _, plain = self.store.line(number)
            x = QFontMetrics(self.font()).horizontalAdvance(plain[:self.matches[1][self.current_match]])
            hbar = self.horizontalScrollBar()
            if not hbar.value() <= x <= hbar.value() + self.viewport().width() - 40:
                hbar.setValue(max(0, x - self.viewport().width() // 3))

    def keyPressEvent(self, event):
        bar = self.verticalScrollBar()
        if event.matches(QKeySequence.Copy):
            self.copy()
        elif event.matches(QKeySequence.SelectAll):
            self.select_all()
        elif event.key() == Qt.Key_Home and event.modifiers() & Qt.ControlModifier:
            bar.setValue(0)
        elif event.key() == Qt.Key_End and event.modifiers() & Qt.ControlModifier:
            bar.setValue(bar.maximum())
        elif event.key() == Qt.Key_PageDown:
            bar.setValue(bar.value() + bar.pageStep())
        elif event.key() == Qt.Key_PageUp:
            bar.setValue(bar.value() - bar.pageStep())
        elif event.key() == Qt.Key_Down:
            bar.setValue(bar.value() + 1)
        elif event.key() == Qt.Key_Up:
            bar.setValue(bar.value() - 1)
        else:
            super().keyPressEvent(event)

    # -- selecting and copying
    def _line_at(self, y):
        return min(self.store.count - 1, self.top_line() + int(y) // self.line_height())

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.store.count:
            number = self._line_at(event.pos().y())
            if event.modifiers() & Qt.ShiftModifier and self._anchor is not None:
                self.selection = tuple(sorted((self._anchor, number)))
            else:
                self._anchor = number
                self.selection = (number, number)
            self.viewport().update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton and self._anchor is not None and self.store.count:
            y = event.pos().y()
            bar = self.verticalScrollBar()
            if y < 0:
                bar.setValue(bar.value() - 1)
            elif y > self.viewport().height():
                bar.setValue(bar.value() + 1)
            number = self._line_at(max(0, min(y, self.viewport().height() - 1)))
            self.selection = tuple(sorted((self._anchor, number)))
            self.viewport().update()

    def contextMenuEvent(self, event):
        menu = QMenu(self)
        copy = menu.addAction("Copy", self.copy)
        copy.setEnabled(self.selection is not None)
        menu.addAction("Select All", self.select_all)
        menu.exec_(event.globalPos())

    def select_all(self):
        if self.store.count:
            self.selection = (0, self.store.count - 1)
            self.viewport().update()

    def selected_text(self):
        if not self.selection:
            return ""
        first, last = self.selection
        return "\n".join(self.store.plain_lines(first, last + 1))

    def copy(self):
        if self.selection:
            QApplication.clipboard().setText(self.selected_text())

    # -- searching
    def set_search(self, text):
        """Highlight every occurrence of text (ignoring case); returns how many."""
        self.matches = self.store.search(text) if text else ([], [])
        self.match_length = len(text)
        self.current_match = 0 if len(self.matches[0]) else -1
        self.viewport().update()
        return len(self.matches[0])

    def show_match(self, index):
        """Make occurrence index the current one and scroll to it."""
        if not len(self.matches[0]):
            return
        self.current_match = index % len(self.matches[0])
        self.scroll_to_line(self.matches[0][self.current_match])
        self.viewport().update()

    # -- the QTextEdit calls the rest of the program makes
    def toPlainText(self):
        return self.store.toPlainText()

    def matches_on_screen(self):
        lines = self.matches[0]
        top = self.top_line()
        return bisect_right(lines, top + self.visible_lines()) - bisect_left(lines, top)
