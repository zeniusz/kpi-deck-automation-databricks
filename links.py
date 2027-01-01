"""Where everything lives: SharePoint, the dashboards, the Genie space, Databricks objects.

One place for every external destination, so the app can link out instead of you hunting for URLs,
and so there is a single source of truth if one ever moves.

The four dashboard URLs here are the SAME ids as `kpis.DATABRICKS_DASHBOARDS` (verified 2026-07-27) —
that dict drives the screenshot capture, this one drives the UI links.
"""

from __future__ import annotations

from pathlib import Path

from settings import (
    BRONZE_SCHEMA,
    CATALOG,
    DECKS_LABEL,
    DECKS_URL,
    GENIE_SPACE_ID,
    GENIE_SPACE_NAME,
    GOLD_SCHEMA,
    VOLUME_ROOT,
    WORKSPACE_ORG_ID,
    WORKSPACE_URL,
    dashboard_url,
)

WORKSPACE = WORKSPACE_URL
ORG = f"?o={WORKSPACE_ORG_ID}" if WORKSPACE_ORG_ID else ""

# ── Where the finished presentations are stored ──────────────────────────────────────────────────
SHAREPOINT_DECKS = DECKS_URL
SHAREPOINT_LABEL = DECKS_LABEL

# ── Dashboards (published views) ─────────────────────────────────────────────────────────────────
DASHBOARDS: dict[str, str] = {
    "Analytics Community": dashboard_url("community"),
    "Learnings / Trainings": dashboard_url("learnings"),
    "Community Events": dashboard_url("events"),
    "Databricks Trainings": dashboard_url("databricks_trainings"),
}

# ── Genie space ──────────────────────────────────────────────────────────────────────────────────
GENIE_SPACES: dict[str, str] = {
    GENIE_SPACE_NAME: f"{WORKSPACE}/genie/rooms/{GENIE_SPACE_ID}{ORG}",
}

# ── Databricks data objects ──────────────────────────────────────────────────────────────────────
BRONZE_SCHEMA_URL = f"{WORKSPACE}/explore/data/{CATALOG}/{BRONZE_SCHEMA}{ORG}"
GOLD_SCHEMA_URL = f"{WORKSPACE}/explore/data/{CATALOG}/{GOLD_SCHEMA}{ORG}"
VOLUMES_ROOT = VOLUME_ROOT

# The local hand-off folder the app writes the finished deck into, ready to copy to the shared drive.
LOCAL_HANDOFF_DIR = str(Path(__file__).parent / "sharepoint_upload")  # real folder
LOCAL_HANDOFF_LABEL = "sharepoint_upload/"  # shown in the UI (no machine-specific path)


def render(st) -> None:
    """Links to everything outside the app. Takes `st` so this module stays import-light."""
    from ui_theme import zone_open

    groups = {
        "Finished decks": {SHAREPOINT_LABEL: SHAREPOINT_DECKS},
        "Dashboards": DASHBOARDS,
        "Databricks": {**GENIE_SPACES, "Bronze schema": BRONZE_SCHEMA_URL, "Gold schema": GOLD_SCHEMA_URL},
    }
    for col, (name, items) in zip(st.columns(len(groups)), groups.items()):
        with col:
            zone_open(name)
            for label, url in items.items():
                st.link_button(label, url, use_container_width=True)
