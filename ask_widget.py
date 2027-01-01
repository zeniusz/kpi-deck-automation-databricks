"""A floating "Ask AI" chat, pinned bottom-right on every page.

Rendered as a `st.popover` that CSS moves into a fixed corner bubble, so it is always reachable but
never competes with the page content. Backed by the same Genie space as the full page — see
`genie_chat.py`.

Streamlit has no native floating widget, so the trick is: render the popover LAST on the page and
let CSS pin that element into a fixed corner bubble.
"""

from __future__ import annotations

import html

import streamlit as st
import streamlit.components.v1 as components

from genie_chat import ask

WIDGET_CSS = """
<style>
/* Streamlit has no floating widget, so the page's last popover is pinned bottom-right. */
div[data-testid="stPopover"]:last-of-type{position:fixed !important;right:24px;bottom:24px;z-index:9990;
  width:auto !important;}
div[data-testid="stPopover"]:last-of-type button[data-testid="stPopoverButton"]{background:#c8102e;
  color:#fff;border:0;border-radius:999px;min-height:52px;padding:0 1.4rem;width:auto;white-space:nowrap;
  font-weight:600;box-shadow:0 4px 14px rgba(120,10,30,.28);}
div[data-testid="stPopover"]:last-of-type button[data-testid="stPopoverButton"]:hover{background:#a50d26;color:#fff;}
div[data-testid="stPopoverBody"]{width:min(560px,94vw) !important;max-height:88svh;overflow-y:auto;}
.ask-title{font-weight:600;font-size:1.05rem;}
.ask-bubble{background:#eef2f7;border-radius:8px;padding:.6rem .85rem;width:fit-content;}
.ask-q{background:var(--accent);color:#fff;border-radius:8px;padding:.5rem .8rem;
  margin:.9rem 0 .5rem auto;max-width:85%;width:fit-content;}
/* The scroll helper is an empty iframe; give it no height. */
div[data-testid="stPopoverBody"] div[data-testid="stElementContainer"]:has(iframe){height:0;overflow:hidden;}
</style>
"""


def _render_thread(pending: str | None = None) -> None:
    """Draw the conversation: greeting when empty, then each exchange oldest-first.

    `pending` is a question that has been asked but not yet answered. It is drawn at the END of the
    transcript — the user's own bubble followed by the typing indicator — so the wait happens where a
    chat's wait belongs: in the thread, above the input.
    """
    if not st.session_state.ask_log and not pending:
        st.markdown(
            "<div class='ask-bubble'>Ask about the KPI data, or how this app works.</div>",
            unsafe_allow_html=True,
        )
        return

    # Oldest first, so the newest exchange ends up nearest the input — like any chat app.
    for q, a in st.session_state.ask_log[-25:]:
        st.markdown(f"<div class='ask-q'>{html.escape(q)}</div>", unsafe_allow_html=True)
        if a.error:
            st.warning(a.error[:200])
        if a.text:
            # A bordered container so the markdown (bold, lists, code) renders properly — a raw
            # HTML div would print the asterisks literally.
            with st.container(border=True):
                st.markdown(a.text)
                if a.about_app:
                    st.caption("About this app")
                elif a.cached:
                    st.caption("From cache — instant")
        if a.rows and a.columns:
            head_md = "| " + " | ".join(a.columns) + " |"
            sep_md = "|" + "|".join(["---"] * len(a.columns)) + "|"
            body_md = "\n".join("| " + " | ".join(r) + " |" for r in a.rows[:20])
            st.markdown(f"{head_md}\n{sep_md}\n{body_md}")
            if len(a.rows) > 20:
                st.caption(f"First 20 of {len(a.rows)} rows — open Ask the Data for all.")
        if a.sql:
            with st.expander("SQL"):
                st.code(a.sql, language="sql")

    if pending:
        # The question the user just sent, then "…is typing". Both inside the transcript, so the
        # input below stays put and the newest content is what you are looking at.
        st.markdown(f"<div class='ask-q'>{html.escape(pending)}</div>", unsafe_allow_html=True)
        st.markdown(
            "<div class='ask-bubble' id='ask-typing' role='status'>Querying Databricks…</div>",
            unsafe_allow_html=True,
        )


def _scroll_to_bottom() -> None:
    """Keep the newest message in view inside the fixed-height transcript.

    st.container(height=…) renders a plain scrollable div that starts at the TOP, so a growing thread
    would leave the user staring at the greeting. There is no Streamlit API for this, hence a tiny
    component that reaches into the parent document and pins every popover scroll box to its foot.
    NOTE: components.html, not st.iframe. Streamlit deprecates the former, but st.iframe REJECTS
    height=0 ("Height must be a positive integer, 'stretch', or 'content'") and a zero-height
    iframe is exactly what this needs — it is a script carrier with nothing to display. Switching
    raised StreamlitInvalidHeightError and broke every page.
    """
    components.html(
        """
        <script>
        const doc = window.parent.document;
        const pin = () => {
          doc.querySelectorAll('div[data-testid="stPopoverBody"] div[data-testid="stVerticalBlock"]')
             .forEach(el => { if (el.scrollHeight > el.clientHeight) el.scrollTop = el.scrollHeight; });
          doc.querySelectorAll('div[data-testid="stPopoverBody"] *').forEach(el => {
             const s = window.parent.getComputedStyle(el);
             if ((s.overflowY === 'auto' || s.overflowY === 'scroll') && el.scrollHeight > el.clientHeight)
               el.scrollTop = el.scrollHeight;
          });
        };
        pin(); setTimeout(pin, 60); setTimeout(pin, 240); setTimeout(pin, 600);
        </script>
        """,
        height=0,
    )


def render_ask_widget(key: str = "dock") -> None:
    """Call at the END of a page. Renders the floating Ask AI chat.

    Chat layout: header with a close button, a fixed-height scrolling transcript, then the input at the foot of
    the panel. Enter sends — there is no Ask button.
    """
    st.markdown(WIDGET_CSS, unsafe_allow_html=True)
    st.session_state.setdefault("ask_log", [])       # [(question, Answer)] oldest-first
    st.session_state.setdefault("ask_conv", None)
    st.session_state.setdefault("ask_pending", None)  # a question injected by a suggestion click
    st.session_state.setdefault("ask_inflight", None)  # asked, drawn, not yet answered
    st.session_state.setdefault(f"ask_n_{key}", 0)    # bumped to reset the input widget
    st.session_state.setdefault("ask_big", False)     # ⤢ expanded to the large panel
    st.session_state.setdefault("ask_shut", False)    # ✕ pressed — close on this run

    if st.session_state.ask_big:
        st.markdown(
            "<style>div[data-testid='stPopoverBody']{width:min(860px,96vw) !important;}</style>",
            unsafe_allow_html=True,
        )
    if st.session_state.ask_shut:
        # Streamlit exposes no way to close a popover, so click its trigger from the page: that is
        # exactly what dismissing it normally does, and it leaves the conversation intact.
        st.session_state.ask_shut = False
        components.html(
            """
            <script>
            const doc = window.parent.document;
            const pops = doc.querySelectorAll('div[data-testid="stPopover"]');
            const btn = pops.length ? pops[pops.length - 1].querySelector('button') : null;
            if (btn) btn.click();
            </script>
            """,
            height=0,
        )

    with st.popover("Ask the data", use_container_width=False, icon=":material/chat_bubble:",
                    help="Ask about the data or how this app works"):
        # ── Title bar: logo + name on the left, icon controls on the right ──────────────────────
        h1, h2, h3, h4 = st.columns([7, 1, 1, 1], vertical_alignment="center")
        with h1:
            st.markdown("<div class='ask-title'>Ask the data</div>", unsafe_allow_html=True)
        with h2:
            # Expand: swaps the panel to a large size. Two sizes only — a drag handle would need a
            # custom component, and this covers the actual need ("show me more history").
            grown = st.session_state.ask_big
            if st.button(":material/open_in_full:", key=f"ask_big_{key}",
                         help="Shrink" if grown else "Expand the window"):
                st.session_state.ask_big = not grown
                st.rerun()
        with h3:
            if st.button(":material/delete:", key=f"ask_clear_{key}", help="Clear the conversation"):
                st.session_state.ask_log = []
                st.session_state.ask_conv = None
                st.session_state.ask_inflight = None
                st.session_state[f"ask_n_{key}"] += 1   # new input key ⇒ box comes back empty
                st.rerun()
        with h4:
            # A real close. Streamlit has no API for it, so we click the popover's own trigger — the
            # same thing your next outside click would do, just on demand.
            if st.button(":material/close:", key=f"ask_x_{key}", help="Close"):
                st.session_state.ask_shut = True
                st.rerun()

        # ── Transcript: a FIXED-HEIGHT scroll region. This is what keeps the input at the bottom —
        # the thread can grow without ever pushing the input out of view. The in-flight question and
        # the typing indicator are drawn INSIDE it, at the end. ─────────────────────────────────
        inflight = st.session_state.ask_inflight
        with st.container(height=620 if st.session_state.ask_big else 430, border=False):
            _render_thread(pending=inflight)

        # ── Input at the foot. Enter submits; no Ask button. ────────────────────────────────────
        # A text_input rather than st.chat_input: chat_input has container placement restrictions
        # and is not reliable inside a popover. text_input reruns on Enter with the new value; the
        # key carries a nonce so a sent question clears the box instead of re-firing.
        nonce = st.session_state[f"ask_n_{key}"]
        typed = st.text_input(
            "Your question", key=f"ask_input_{key}_{nonce}", label_visibility="collapsed",
            placeholder="Ask a question and press Enter…",
            disabled=bool(inflight),
        )
        _scroll_to_bottom()

        # Two-phase send. Phase 1: record the question and rerun immediately, so the user sees their
        # own bubble and "…is typing" straight away. Phase 2 (below) actually calls Genie. Without
        # this split, the 20–40s Genie call blocks the run that would have drawn them.
        if not inflight:
            question = typed.strip() or (st.session_state.ask_pending or "").strip()
            st.session_state.ask_pending = None
            if question:
                st.session_state.ask_inflight = question
                st.session_state[f"ask_n_{key}"] += 1   # fresh, empty input on the next run
                st.rerun()
        else:
            from genie_chat import answer_about_app

            if answer_about_app(inflight):
                answer = ask(inflight)          # instant, local knowledge
            else:
                answer = ask(inflight, conversation_id=st.session_state.ask_conv)
            if answer.conversation_id:
                st.session_state.ask_conv = answer.conversation_id
            st.session_state.ask_log.append((inflight, answer))
            st.session_state.ask_inflight = None
            st.rerun()   # redraw so the new exchange replaces the typing indicator
