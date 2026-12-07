# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""The user guide inside the program.

docs/USER_GUIDE.md is the one source: GitHub shows it as a page, and this
window shows it as a tree of topics built from its headings (# is the
welcome page, ## a chapter, ### a topic).  A chapter's page holds its own
text and all of its topics; a topic's page holds just that topic.  Links to
"#a-heading" go to that topic, as they do on GitHub; other links open in the
web browser.  The search box keeps the topics whose title or text contains
the words typed, and the first match on the page is selected.
"""
import os
import re

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices, QTextDocument
from PyQt5.QtWidgets import (QDialog, QLineEdit, QSplitter, QTextBrowser, QTreeWidget,
                             QTreeWidgetItem, QVBoxLayout, QWidget)

GUIDE = os.path.join("docs", "USER_GUIDE.md")
_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_IMG = re.compile(r"<img ([^>]*?)/?>")


def slug(title):
    """The anchor GitHub gives a heading: lower case, punctuation other than
    hyphens removed, spaces turned into hyphens."""
    text = re.sub(r"[^\w\- ]", "", title.lower())
    return text.replace(" ", "-")


class Topic:
    def __init__(self, level, title):
        self.level, self.title, self.slug = level, title, slug(title)
        self.lines = []
        self.children = []

    @property
    def own_text(self):
        return "\n".join(self.lines).strip("\n")

    def page(self):
        """The topic's page in Markdown: its heading, its text and its topics
        (the welcome page lists the chapters instead)."""
        parts = [f"{'#' * min(self.level, 2)} {self.title}", self.own_text]
        if self.level == 1:
            parts.append("**Chapters:**")
            parts.append("\n".join(f"- [{c.title}](#{c.slug})" for c in self.children))
        else:
            for child in self.children:
                parts += [f"### {child.title}", child.own_text]
        return "\n\n".join(p for p in parts if p)

    def all_text(self):
        return " ".join([self.title, self.own_text] + [c.all_text() for c in self.children]).lower()


def parse_guide(text):
    """Split the guide into its welcome topic, with chapters and topics under it."""
    text = _COMMENT.sub("", text)
    root = None
    current = None
    in_code = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_code = not in_code
        match = None if in_code else _HEADING.match(line)
        if match:
            level, title = len(match.group(1)), match.group(2)
            topic = Topic(level, title)
            if level == 1 or root is None:
                topic.level = 1
                root = topic
            elif level == 2 or not root.children:
                topic.level = 2
                root.children.append(topic)
            else:
                root.children[-1].children.append(topic)
            current = topic
        elif current is not None:
            current.lines.append(line)
    if root is None:
        root = Topic(1, "User guide")
    return root


class HelpWindow(QDialog):

    def __init__(self, base_dir, parent=None):
        super().__init__(parent)
        self.setWindowTitle("LIN-CP Parser Help")
        self.setWindowFlags(Qt.Window | Qt.WindowCloseButtonHint | Qt.WindowMaximizeButtonHint
                            | Qt.WindowMinimizeButtonHint)
        self.resize(1100, 760)
        self.docs_dir = os.path.join(base_dir, "docs")
        try:
            with open(os.path.join(base_dir, GUIDE), encoding="utf-8") as f:
                self.root = parse_guide(f.read())
        except OSError as error:
            self.root = Topic(1, "User guide")
            self.root.lines = [f"The user guide could not be read: {error}"]

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search the guide")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter_topics)
        self.search.returnPressed.connect(self.next_match)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.items = {}
        self.topics = {}
        self._add(self.tree.invisibleRootItem(), self.root)
        self.tree.expandToDepth(0)
        self.tree.currentItemChanged.connect(lambda item, _old: self._show(item))

        self.browser = QTextBrowser()
        self.browser.setOpenLinks(False)
        self.browser.setSearchPaths([self.docs_dir])
        self.browser.anchorClicked.connect(self.follow_link)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(self.search)
        left_layout.addWidget(self.tree)
        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(self.browser)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([280, 820])
        layout = QVBoxLayout(self)
        layout.addWidget(splitter)
        self.shown = None
        self.show_topic(self.root.slug)

    def _add(self, parent_item, topic):
        item = QTreeWidgetItem(parent_item, [topic.title])
        item.setData(0, Qt.UserRole, topic.slug)
        self.items[topic.slug] = item
        self.topics[topic.slug] = topic
        for child in topic.children:
            self._add(item, child)

    # -- showing a topic
    def show_topic(self, topic_slug):
        """Select the topic with that anchor; returns False if there is none."""
        item = self.items.get(topic_slug)
        if item is None:
            return False
        item.setHidden(False)
        self.tree.setCurrentItem(item)
        self._show(item)
        return True

    def _show(self, item):
        if item is None:
            return
        topic = self.topics[item.data(0, Qt.UserRole)]
        if topic is self.shown:
            return
        self.shown = topic
        document = QTextDocument()
        document.setMarkdown(topic.page())
        # Pictures are scaled to the page width; Markdown cannot give a size.
        width = max(300, self.browser.viewport().width() - 40)
        html = _IMG.sub(lambda m: f'<img {m.group(1)} width="{width}" />', document.toHtml())
        self.browser.setHtml(html)
        self.browser.verticalScrollBar().setValue(0)
        if self.search.text().strip():
            self.browser.find(self.search.text().strip())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.shown is not None:
            topic, self.shown = self.shown, None
            self._show(self.items[topic.slug])

    def follow_link(self, url):
        if url.scheme() in ("", "file") and url.fragment():
            self.show_topic(url.fragment())
        elif url.scheme() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)

    # -- searching
    def filter_topics(self, text):
        words = text.lower().split()
        by_title = by_text = None
        for topic_slug, item in self.items.items():
            topic = self.topics[topic_slug]
            keep = all(w in topic.all_text() for w in words)
            item.setHidden(not keep)
            if keep and words:
                item.setExpanded(True)
                if topic.level == 1:
                    continue
                if by_title is None and all(w in topic.title.lower() for w in words):
                    by_title = item
                own = f"{topic.title} {topic.own_text}".lower()
                if by_text is None and all(w in own for w in words):
                    by_text = item
        # The topic named by the words, else the first whose own text has them.
        first = by_title or by_text
        if first is not None:
            self.shown = None
            self.tree.setCurrentItem(first)
            self._show(first)

    def next_match(self):
        text = self.search.text().strip()
        if text and not self.browser.find(text):
            cursor = self.browser.textCursor()
            cursor.movePosition(cursor.Start)
            self.browser.setTextCursor(cursor)
            self.browser.find(text)

    def visible_topics(self):
        return [slug_ for slug_, item in self.items.items() if not item.isHidden()]
