# Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware
"""The user guide and the Help window that shows it."""
import os
import re

from PyQt5.QtCore import QUrl

from conftest import REPO
from help_window import GUIDE, parse_guide, slug

TEXT = open(os.path.join(REPO, GUIDE), encoding="utf-8").read()


def _topics(topic):
    yield topic
    for child in topic.children:
        yield from _topics(child)


def test_every_heading_is_a_topic_and_every_link_leads_to_one():
    root = parse_guide(TEXT)
    slugs = {t.slug for t in _topics(root)}
    prose = re.sub(r"^```.*?^```", "", TEXT, flags=re.M | re.S)       # # in a code block is not a heading
    headings = [m.group(2) for m in re.finditer(r"^(#{1,3}) (.+)$", prose, re.M)]
    assert {slug(h) for h in headings} == slugs and len(slugs) == len(headings)   # no two alike
    links = set(re.findall(r"\]\(#([^)]+)\)", TEXT))
    assert links and links <= slugs, links - slugs
    for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", TEXT):
        assert os.path.exists(os.path.join(REPO, "docs", image)), image


def test_slugs_follow_github():
    assert slug("Hide N/A values") == "hide-na-values"
    assert slug("CRC-32 colors") == "crc-32-colors"
    assert slug("Step buttons and Go to") == "step-buttons-and-go-to"


def test_guide_covers_every_toolbar_button_and_panel(gui):
    tips = [gui["button_layout"].itemAt(i).widget().toolTip() for i in range(gui["button_layout"].count())
            if gui["button_layout"].itemAt(i).widget()]
    assert len(tips) == 9 and tips[-1].startswith("Help")
    titles = [t.title for t in _topics(parse_guide(TEXT))]
    for topic in ("Reset Timer", "Hide N/A values", "Saving logs", "Clear all data", "Live data",
                  "Frame number or time", "The debug window", "Opening files"):
        assert topic in titles
    tabs = gui["right_tab_widget"]
    for i in range(tabs.count()):
        assert f"**{tabs.tabText(i)}**" in TEXT
    source = open(os.path.join(REPO, "main.py"), encoding="utf-8").read()
    panels = set(re.findall(r'CollapsibleBox\("([^"]+)"\)', source))
    assert len(panels) == 17
    described = " ".join(re.findall(r"\*\*([^*]+)\*\*", TEXT))     # the names in bold
    for name in panels:
        assert re.search(rf"\b{re.escape(name)}\b", described), name


def test_help_window_opens_on_f1_shows_topics_and_searches(gui):
    gui["help_shortcut"].activated.emit()
    window = gui["help_window"]
    assert window.isVisible() and len(window.items) > 40
    assert window.show_topic("reset-timer")
    assert "makes the frame under the slider" in window.browser.toPlainText()
    window.follow_link(QUrl("#crc-32-colors"))
    assert window.tree.currentItem().text(0) == "CRC-32 colors"
    assert "Dark yellow" in window.browser.toPlainText()
    window.search.setText("modbus")
    visible = window.visible_topics()
    assert "modbus-tabs" in visible and "glossary" not in visible
    assert window.tree.currentItem().text(0) == "Modbus tabs"
    window.search.clear()
    assert len(window.visible_topics()) == len(window.items)
    gui["open_help"]("frame-types")                       # a second open reuses the window
    assert gui["help_window"] is window and window.tree.currentItem().text(0) == "Frame types"
    window.close()


def test_the_executable_bundles_the_guide():
    spec = open(os.path.join(REPO, "main.spec"), encoding="utf-8").read()
    assert "('docs/USER_GUIDE.md', 'docs/')" in spec and "('docs/images/*.png', 'docs/images/')" in spec
