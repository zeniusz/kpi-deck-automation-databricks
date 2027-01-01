"""Overview page: the tasks, the last load and the links."""

from __future__ import annotations

import html
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ask_widget import render_ask_widget  # noqa: E402
import links  # noqa: E402
from run_manifest import last_run  # noqa: E402
from session_status import session_state  # noqa: E402
from ui_theme import card_link, inject_css, section_open, title  # noqa: E402

inject_css()
title("Monthly KPI update")

card_link("full-run", "Run the full month", "Load the new Excel files, then rebuild the PowerPoint from them.",
          main=True)
for row in (
    [("load", "Load files to Databricks", "Clean the Excel exports and add them to the tables."),
     ("presentation", "Update the presentation", "New numbers and charts in the same PowerPoint.")],
    [("reports", "Write a report", "What changed this month, as Word or Markdown."),
     ("tagging", "Tag a template", "Mark which shapes in a deck the app may change.")],
):
    for col, card in zip(st.columns(2), row):
        with col:
            card_link(*card)

prev = last_run()
sess = session_state()
notes = []
if prev:
    notes.append(
        f"Last load: <b>{html.escape(prev.timestamp)}</b>, {prev.total_rows:,} rows, "
        f"<code>{html.escape(', '.join(t.split('.')[-1] for t in prev.tables) or '—')}</code>"
    )
if not sess.exists or sess.looks_stale:
    notes.append(
        "Dashboard screenshots need a Databricks sign-in. The button is in <b>Update the "
        "presentation</b> and <b>Full monthly run</b>."
    )
for n in notes:
    st.markdown(f"<div class='small-note' style='margin-top:.5rem'>{n}</div>", unsafe_allow_html=True)

section_open(None, "Links")
links.render(st)

render_ask_widget("0_home")
