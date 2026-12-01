"""
opportunities_view.py — D-228. The back office Monitoring page's
"Opportunities" tab: what monitor_opportunities.py found (events, awards,
competitions, calls, programmes), sorted by the last day each is of use.

A row's ⋮ menu marks it interested, applied or dismissed (or back to new);
clicking it opens the details, with a notes field. Dismissed ones never come
back from the monitor (it skips every name and link already known).
"""

from datetime import date, datetime, timezone

import streamlit as st

import monitor_opportunities as O
import table_view as tv

KIND_LABEL = {"event": "🎤 Event", "award": "🏆 Award", "competition": "🥇 Competition",
              "call": "📣 Call", "programme": "🚀 Programme"}
STATUS_LABEL = {"new": ("🆕 New", 0), "url_flagged": ("⚠️ Link to check", 1),
                "interested": ("⭐ Interested", 2), "applied": ("✅ Applied", 3),
                "dismissed": ("⚫ Dismissed", 4)}
VIEWS = ["Open", "Dismissed", "Past"]


def _load(admin) -> list[dict]:
    try:
        return (admin.table("opportunities").select("*")
                .order("created_at", desc=True).limit(500).execute().data) or []
    except Exception as e:
        st.error(f"Could not load opportunities: {e}")
        return []


def _set(admin, row_id: str, updates: dict) -> None:
    updates = {**updates, "updated_at": datetime.now(timezone.utc).isoformat()}
    admin.table("opportunities").update(updates).eq("id", row_id).execute()


def _when(r: dict) -> str:
    s, e = O.parse_day(r.get("starts_on")), O.parse_day(r.get("ends_on"))
    if s and e and e != s:
        return f"{s:%d %b} – {e:%d %b %Y}"
    return f"{s or e:%d %b %Y}" if (s or e) else ""


def _in_view(r: dict, view: str, today: date) -> bool:
    if view == "Dismissed":
        return r.get("status") == "dismissed"
    if r.get("status") == "dismissed":
        return False
    closed = O.is_closed(r, today)
    return closed if view == "Past" else not closed


def _actions(r: dict) -> list[dict]:
    s = r.get("status")
    acts = [{"id": "open", "label": "Details", "icon": "🔎"}]
    if s != "interested":
        acts.append({"id": "interested", "label": "Interested", "icon": "⭐"})
    if s != "applied":
        acts.append({"id": "applied", "label": "Applied / registered", "icon": "✅"})
    if s != "dismissed":
        acts.append({"id": "dismissed", "label": "Dismiss", "icon": "⚫"})
    else:
        acts.append({"id": "new", "label": "Back to new", "icon": "↩️"})
    return acts


@st.dialog("Opportunity", width="large")
def _details(admin, r: dict) -> None:
    st.markdown(f"### {r['name']}")
    st.caption(" · ".join(x for x in (
        KIND_LABEL.get(r.get("kind"), r.get("kind")), r.get("organiser"),
        _when(r), r.get("location"),
        r.get("cost") if (r.get("cost") or "").lower() != "unknown" else None) if x))
    d = O.parse_day(r.get("deadline"))
    if d:
        st.markdown(f"**Deadline:** {d:%d %B %Y}")
    if r.get("summary"):
        st.write(r["summary"])
    if r.get("relevance_reason"):
        st.markdown(f"**Why for RECOSA:** {r['relevance_reason']}")
    elig = r.get("startup_eligible")
    st.caption("Open to a startup like RECOSA: "
               + ({True: "yes", False: "no", None: "unclear"}[elig]))
    if r.get("url"):
        st.link_button("Open the page ↗", r["url"])
        if r.get("status") == "url_flagged":
            st.warning(f"The link failed its check ({r.get('url_check_reason') or 'unknown'}). "
                       "Check it before relying on it.")
    else:
        st.info("No link found: search for it by name.")
    st.caption(f"Found {r.get('created_at', '')[:10]} by “{r.get('source') or '?'}”.")
    notes = st.text_area("Notes", value=r.get("notes") or "", key=f"opp_notes_{r['id']}")
    if st.button("Save notes", key=f"opp_save_{r['id']}"):
        _set(admin, r["id"], {"notes": notes.strip() or None})
        st.rerun()


def render(admin) -> None:
    today = datetime.now(timezone.utc).date()
    rows = _load(admin)

    c1, c2 = st.columns([1, 3])
    with c1:
        if st.button("▶ Run now", type="primary", use_container_width=True, key="run_opps"):
            with st.spinner("Searching for events, awards and calls — a few minutes..."):
                try:
                    from monitor_opportunities import run_opportunities_monitoring
                    res = run_opportunities_monitoring(triggered_by="manual")
                    st.success(f"{res.get('saved', 0)} new"
                               + (f", {res['flagged']} with a link to check" if res.get("flagged") else "")
                               + f", {res.get('skipped', 0)} already known.")
                    st.rerun()
                except Exception as e:
                    st.error(f"Monitor failed: {e}")
    with c2:
        st.caption("Events, awards, competitions, calls and programmes in AI and compliance. "
                   "Searched every Monday; the queries are under Sources → Opportunities. "
                   f"Anything closing within {O.CLOSING_DAYS} days is also in the daily email.")

    soon = O.closing_soon(rows, today)
    if soon:
        st.warning("**Closing soon:** " + "; ".join(
            f"{r['name']} ({O.last_day(r):%d %b})" for r in soon))

    view = st.radio("Show", VIEWS, horizontal=True, key="opp_view")
    shown = [r for r in rows if _in_view(r, view, today)]
    by_id = {r["id"]: r for r in shown}

    hit = tv.table(
        [{"id": r["id"], "cells": {
            "last": O.last_day(r),
            "kind": (KIND_LABEL.get(r.get("kind"), r.get("kind")), r.get("kind")),
            "name": r["name"],
            "org": r.get("organiser"),
            "when": (_when(r), r.get("starts_on") or ""),
            "where": r.get("location"),
            "status": STATUS_LABEL.get(r.get("status"), (r.get("status"), 9)),
        }, "actions": _actions(r)} for r in shown],
        [{"key": "last", "label": "Deadline / date", "kind": "date"},
         {"key": "kind", "label": "Type"},
         {"key": "name", "label": "Name"},
         {"key": "org", "label": "Organiser"},
         {"key": "when", "label": "When"},
         {"key": "where", "label": "Where"},
         {"key": "status", "label": "Status"}],
        key=f"opps_{view.lower()}",
        sort=("last", "desc" if view == "Past" else "asc"),
        empty="Nothing here yet." if view == "Open" else "Nothing here.",
    )
    if hit and hit["row"] in by_id:
        r = by_id[hit["row"]]
        if hit["action"] == "open":
            _details(admin, r)
        else:
            _set(admin, r["id"], {"status": hit["action"]})
            st.rerun()
