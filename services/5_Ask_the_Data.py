"""ASK THE DATA — a chat over the Databricks tables, powered by the Genie space.

Not a bolted-on chatbot: it asks the "Analytics Department Activities" Genie space, which is configured
over these exact tables, governed by the same Unity Catalog permissions, and answers by generating
and running real SQL. So the figures cannot drift from the dashboards, and every answer shows the
SQL it ran — you can verify a number rather than trust it.
"""

from __future__ import annotations

import html
import sys
from pathlib import Path

import streamlit as st
from settings import BRONZE_FQN, GOLD_FQN

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import links  # noqa: E402
from genie_chat import SUGGESTED_QUESTIONS, ask  # noqa: E402
from ui_theme import inject_css, section_open, title  # noqa: E402

inject_css()
title("Ask the data")

AVATARS = {"user": ":material/person:", "assistant": ":material/database:"}

st.session_state.setdefault("chat", [])          # list of (role, Answer|str)
st.session_state.setdefault("conversation_id", None)
st.session_state.setdefault("pending_q", None)


# ── Suggested questions ─────────────────────────────────────────────────────────────────────────

if not st.session_state.chat:
    cols = st.columns(2)
    for i, q in enumerate(SUGGESTED_QUESTIONS):
        with cols[i % 2]:
            if st.button(q, key=f"sq_{i}", use_container_width=True):
                # Rerun so the question is picked up below on this same interaction, instead of
                # waiting for the user's next click.
                st.session_state.pending_q = q
                st.rerun()

if st.session_state.chat:
    if st.button("Clear conversation"):
        st.session_state.chat = []
        st.session_state.conversation_id = None
        st.rerun()


# ── The conversation ────────────────────────────────────────────────────────────────────────────
typed = st.chat_input("Ask about learnings, trainings, community, Guild or events…")
question = typed or st.session_state.pending_q
st.session_state.pending_q = None

for role, payload in st.session_state.chat:
    with st.chat_message(role, avatar=AVATARS[role]):
        if role == "user":
            st.markdown(payload)
        else:
            if payload.error:
                st.warning(f"Genie couldn't answer that: {payload.error}")
            if payload.text:
                st.markdown(payload.text)
            if payload.rows and payload.columns:
                head = "| " + " | ".join(payload.columns) + " |"
                sep = "|" + "|".join(["---"] * len(payload.columns)) + "|"
                body = "\n".join("| " + " | ".join(r) + " |" for r in payload.rows[:50])
                st.markdown(f"{head}\n{sep}\n{body}")
                if len(payload.rows) > 50:
                    st.caption(f"Showing the first 50 of {len(payload.rows)} rows.")
            if payload.sql:
                with st.expander("SQL Genie ran"):
                    st.code(payload.sql, language="sql")
                    if payload.description:
                        st.caption(payload.description)

if question:
    st.session_state.chat.append(("user", question))
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.markdown(question)
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        with st.spinner("Genie is querying Databricks…"):
            answer = ask(question, conversation_id=st.session_state.conversation_id)
        if answer.conversation_id:
            st.session_state.conversation_id = answer.conversation_id
        if answer.error:
            st.warning(f"Genie couldn't answer that: {answer.error}")
        if answer.text:
            st.markdown(answer.text)
        if answer.rows and answer.columns:
            head = "| " + " | ".join(answer.columns) + " |"
            sep = "|" + "|".join(["---"] * len(answer.columns)) + "|"
            body = "\n".join("| " + " | ".join(r) + " |" for r in answer.rows[:50])
            st.markdown(f"{head}\n{sep}\n{body}")
        if answer.sql:
            with st.expander("SQL Genie ran"):
                st.code(answer.sql, language="sql")
                if answer.description:
                    st.caption(answer.description)
    st.session_state.chat.append(("assistant", answer))


g1, g2 = st.columns(2)
with g1:
    for name, url in links.GENIE_SPACES.items():
        st.link_button(f"Open {name} in Databricks", url, use_container_width=True)
with g2:
    st.link_button(links.SHAREPOINT_LABEL, links.SHAREPOINT_DECKS, use_container_width=True)
