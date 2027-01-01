"""Shared UI for the two-part pipeline app: the styles plus the small helpers
both pages use.

The app is split into two programs that run INDEPENDENTLY (see app.py):
  Part 1 — pages/1_Load_to_Databricks.py : Excel → UC Volume archive → clean/derive → append rows
  Part 2 — pages/2_Update_Presentation.py: detect new data → refresh dashboards → update the deck

Everything visual lives here so both pages look identical without duplicating the CSS.
"""

from __future__ import annotations

import html
import io
import threading
from pathlib import Path

import streamlit as st

BASE = Path(__file__).parent
INPUT_DIR = BASE / "presentations" / "input"
OUTPUT_DIR = BASE / "presentations" / "output"
CHART_DIR = BASE / "charts" / "output"
EXCEL_DIR = BASE / "excel_input"
# Dedicated hand-off folder: the final, correctly-named deck always lands here, ready to be
# copied into the SharePoint "Enablement KPIs/2026" library (no local SharePoint sync exists).
SHAREPOINT_DIR = BASE / "sharepoint_upload"


def ensure_dirs() -> None:
    for folder in [INPUT_DIR, OUTPUT_DIR, CHART_DIR, SHAREPOINT_DIR, EXCEL_DIR, BASE / "templates"]:
        folder.mkdir(parents=True, exist_ok=True)


CSS = """
<style>
/* Colours come from .streamlit/config.toml; only what Streamlit has no setting for lives here. */
:root{--accent:#1f4e8c;--panel:#ffffff;--border:#d5dbe4;--text:#17202e;--muted:#556173;
  --ok:#1a7145;--warn:#8a5300;}
.block-container{padding-top:3rem;padding-bottom:7rem;max-width:1080px;}
h1,h2,h3{text-wrap:balance;letter-spacing:-.01em;}
.step-title{font-weight:600;font-size:1.15rem;margin:1.6rem 0 .2rem;color:var(--text);}
.step-title .n{color:var(--muted);font-variant-numeric:tabular-nums;margin-right:.55rem;}
.small-note{font-size:.875rem;color:var(--muted);line-height:1.5;}
.small-note b{color:var(--text);font-weight:600;}
.small-note code,.plan-box code,.flagbox code{font-size:.85em;color:var(--text);background:#e7ecf3;
  overflow-wrap:anywhere;}
.ok,.small-note.ok{color:var(--ok);font-weight:600;}
.warn,.small-note.warn{color:var(--warn);font-weight:600;}
.kpi-card{border:1px solid var(--border);border-radius:8px;padding:.9rem 1rem;background:var(--panel);
  height:100%;}
.kpi-title{color:var(--muted);font-size:.875rem;}
.kpi-value{font-size:1.6rem;font-weight:650;margin-top:.15rem;font-variant-numeric:tabular-nums;}
.plan-box,.flagbox{border:1px solid var(--border);border-radius:8px;padding:.8rem 1rem;margin:.5rem 0;
  background:var(--panel);font-size:.93rem;}
.flagbox{background:#fdf4e3;border-color:#ecd3a3;}
.mode-tag{display:inline-block;padding:1px 8px;border-radius:4px;font-size:.8rem;font-weight:600;
  background:#e3ebf6;color:var(--accent);}
.plan-box summary{cursor:pointer;color:var(--accent);margin-top:.35rem;}
.zone-title{font-weight:600;margin:.9rem 0 .35rem;}
div[data-testid="stFileUploaderDropzone"],section[data-testid="stFileUploaderDropzone"],
div[data-testid="stExpander"] details{background:var(--panel);}
/* Task cards on the overview: the whole card is the link. */
a.card-link{display:block;height:100%;text-decoration:none !important;color:var(--text) !important;
  border-radius:10px;}
.part-card{border:1px solid var(--border);border-radius:10px;padding:1.1rem 1.25rem;background:var(--panel);
  height:100%;min-height:104px;transition:border-color .15s;}
.part-card b{display:block;font-size:1.1rem;font-weight:600;margin-bottom:.25rem;}
.part-card span{color:var(--muted);font-size:.93rem;line-height:1.5;}
.part-card.main{background:var(--accent);border-color:var(--accent);padding:1.5rem;}
.part-card.main b{font-size:1.4rem;color:#fff;}
.part-card.main span{color:#dbe6f5;font-size:1rem;}
a.card-link:hover .part-card{border-color:var(--accent);}
a.card-link:hover .part-card.main{background:#183f73;}
a.card-link:focus-visible{outline:3px solid var(--accent);outline-offset:3px;}
/* Two programme names must not be cut to the same few letters. */
span[data-baseweb="tag"]{max-width:none !important;}
@media (prefers-reduced-motion:reduce){*{transition:none !important;animation:none !important;}}
</style>
"""


def prewarm_warehouse() -> None:
    """Kick the SQL warehouse awake in a BACKGROUND thread, once per session.

    A cold X-Small warehouse takes ~30s to start, and that wait used to land on whatever the user
    clicked first. Firing a trivial query as soon as the app opens means it is usually already
    running by the time it is needed. Never blocks and never raises — purely opportunistic.
    """
    if st.session_state.get("_warehouse_prewarmed"):
        return
    st.session_state["_warehouse_prewarmed"] = True

    def _warm() -> None:
        try:
            # Genie's client build + auth also happens here, so the first question is quicker.
            try:
                from genie_chat import warm_up

                warm_up()
            except Exception:  # noqa: BLE001
                pass
            from databricks_client import _connect

            conn = _connect()
            try:
                cur = conn.cursor()
                try:
                    cur.execute("SELECT 1")
                    cur.fetchone()
                finally:
                    cur.close()
            finally:
                conn.close()
        except Exception:  # noqa: BLE001 — best-effort; the UI must not care
            pass

    threading.Thread(target=_warm, daemon=True).start()


def inject_css() -> None:
    """Call at the top of every page. Page CONFIG is owned by app.py's st.navigation, so this only
    injects the theme (calling set_page_config again from a page would raise)."""
    st.markdown(CSS, unsafe_allow_html=True)
    ensure_dirs()
    prewarm_warehouse()


def apply_theme(page_title: str, icon: str = ":material/bar_chart:") -> None:
    """Back-compat for running a page file directly (streamlit run pages/1_....py)."""
    try:
        st.set_page_config(page_title=page_title, page_icon=icon, layout="wide")
    except Exception:  # noqa: BLE001 — already configured by app.py; harmless
        pass
    inject_css()


def title(text: str) -> None:
    st.title(text, anchor=False)


def section_open(num, title_text: str) -> None:
    """Heading of a step. Pass num=None when the sections are not a sequence."""
    n = f"<span class='n'>{num}</span>" if num else ""
    st.markdown(
        f"<div class='step-title' role='heading' aria-level='2'>{n}{title_text}</div>",
        unsafe_allow_html=True,
    )


def zone_open(title: str) -> None:
    st.markdown(f"<div class='zone-title'>{title}</div>", unsafe_allow_html=True)


def card_link(url_path: str, heading: str, line: str, main: bool = False) -> None:
    """A whole card that is the link. `url_path` must match the `url_path=` given to st.Page in app.py."""
    st.markdown(
        f"<a class='card-link' href='/{url_path}' target='_self'>"
        f"<div class='part-card{' main' if main else ''}'><b>{heading}</b><span>{line}</span></div></a>",
        unsafe_allow_html=True,
    )


def fmt_preview(value):
    if isinstance(value, int):
        return f"{value:,}"
    if isinstance(value, float):
        return f"{value:,.1f}"
    return str(value)


def flag(text_html: str) -> None:
    """Render a data-quality / decision flag (see the data-quality audit)."""
    st.markdown(f"<div class='flagbox'>{text_html}</div>", unsafe_allow_html=True)


def progress_ui():
    """Create the progress bar + status line + log area, and return (step, log_ok, done).

    Both pages need the same live-progress surface. The engines
    (`excel_ingestion.execute_write`, `dashboard_capture.capture_dashboard_images`) stay
    UI-agnostic — they RETURN log lines/warnings, and the caller feeds them to `log_ok`.
    """
    bar = st.progress(0.0, text="Starting…")
    status = st.empty()
    log_area = st.container()

    def step(pct: float, msg: str) -> None:
        bar.progress(min(max(pct, 0.0), 1.0), text=msg)
        status.markdown(
            f"<div class='small-note'>{html.escape(msg)}</div>", unsafe_allow_html=True
        )

    def log_ok(msg: str) -> None:
        with log_area:
            st.markdown(f"{html.escape(msg)}", unsafe_allow_html=True)

    def done(msg: str = "Done.") -> None:
        step(1.0, msg)
        status.empty()

    return step, log_ok, done


def deck_tags(file_bytes: bytes, prefix: str) -> list[str]:
    """All `<prefix>:` tag values in a PPTX (e.g. deck_tags(b, "chart") -> ["revenue_by_country"]).

    """
    from pptx import Presentation

    from pptx_refresher import (
        MANUAL_CHART_KEYS,
        MANUAL_SLIDE_NUMBERS,
        detect_tag,
        walk_shapes,
    )

    deck = Presentation(io.BytesIO(file_bytes))
    tags = [
        detect_tag(shape, prefix)
        for slide_number, slide in enumerate(deck.slides, start=1)
        if slide_number not in MANUAL_SLIDE_NUMBERS
        for shape in walk_shapes(slide.shapes)
        if detect_tag(shape, prefix)
    ]
    if prefix == "chart":
        tags = [tag for tag in tags if tag not in MANUAL_CHART_KEYS]
    return tags
