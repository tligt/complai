import time
import json
import requests
import streamlit as st
from datetime import datetime, timezone

from mistral_text import message_text
from database import (
    # Regulatory
    load_regulatory_updates,
    approve_regulatory_update,
    reject_regulatory_update,
    create_client_alerts,
    ingest_alert_to_qdrant,
    mark_alert_ingested,
    save_regulatory_update,
    # Marketing
    load_marketing_updates,
    approve_marketing_update,
    reject_marketing_update,
    save_linkedin_draft,
    save_marketing_update,
    # Sources
    load_monitoring_sources,
    save_monitoring_source,
    update_monitoring_source,
    delete_monitoring_source,
    # Runs
    load_monitor_runs,
    get_supabase_admin,
)
from email_sender import send_regulatory_alert
from i18n import alert_title
import monitoring_queue as MQ
import table_view as tv
from slug_generation import slugify

st.title("Monitoring")
st.caption("Regulatory and marketing monitoring — review, approve, and publish.")


# ── Freshness gating helper ─────────────────────────────────────
# Applies to the "Publish to Compliance Pulse" and "Send email alert"
# controls only. Does NOT affect KB ingestion — old-but-valid
# regulatory content is still useful in the knowledge base regardless
# of age.

FRESHNESS_THRESHOLD_DAYS = 21  # adjust as needed


def compute_age_days(published_at: str | None) -> int | None:
    """Returns age in days from published_at to now, or None if missing/invalid."""
    if not published_at:
        return None
    try:
        pub_dt = datetime.fromisoformat(published_at.replace("Z", "+00:00"))
        if pub_dt.tzinfo is None:
            pub_dt = pub_dt.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        return (now - pub_dt).days
    except Exception:
        return None


def freshness_status(published_at: str | None) -> dict:
    """
    Returns {"is_fresh": bool, "age_days": int|None, "reason": str|None}

    is_fresh=False means the Pulse/alert controls should be gated
    (disabled by default, with a manual override available).
    """
    age_days = compute_age_days(published_at)
    if age_days is None:
        return {"is_fresh": False, "age_days": None, "reason": "No publish date on record"}
    if age_days > FRESHNESS_THRESHOLD_DAYS:
        return {"is_fresh": False, "age_days": age_days,
                 "reason": f"Published {age_days} days ago (over {FRESHNESS_THRESHOLD_DAYS}-day freshness threshold)"}
    return {"is_fresh": True, "age_days": age_days, "reason": None}


def _format_as_markdown(plain_text: str, title: str = "") -> str | None:
    """
    Converts plain, unformatted article text into clean Markdown —
    headers for natural sections, bold for emphasis, bullet/numbered
    lists where the content implies a list. Doesn't rewrite the
    content, just adds structure.
    """
    import os
    api_key = os.environ.get("MISTRAL_API_KEY", "")
    if not api_key:
        st.error("MISTRAL_API_KEY not set.")
        return None

    system_prompt = (
        "You format plain article text into clean Markdown for a compliance "
        "SaaS blog. Add structure only — do not rewrite, shorten, or change "
        "the wording or meaning of the content.\n\n"
        "Rules:\n"
        "- Add a single # title at the top only if a title isn't already "
        "implied by the first line.\n"
        "- Use ## for natural section headers where the text shifts topic "
        "(don't invent headers that aren't implied by the content).\n"
        "- Use **bold** sparingly, only for genuinely emphasised terms or "
        "key figures/dates.\n"
        "- Convert clearly enumerable content (steps, lists of items) into "
        "- bullet or 1. numbered lists.\n"
        "- Preserve paragraph breaks as-is.\n"
        "- Do not add content, opinions, or a call-to-action that wasn't in "
        "the original text.\n"
        "- Return ONLY the Markdown — no preamble, no explanation, no code "
        "fences."
    )

    user_prompt = f"TITLE (for context, don't necessarily repeat as a heading): {title}\n\n{plain_text}"

    try:
        response = requests.post(
            "https://api.mistral.ai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                # D-178: medium — a mechanical reformat; large now reasons
                # first (30-45 s, 45 s limit) and medium answers in ~2 s.
                "model": "mistral-medium-latest",
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": 2000,
            },
            timeout=45,
        )
        response.raise_for_status()
        _j = response.json()
        from database import log_mistral_usage
        log_mistral_usage(_j, "monitoring_format")
        return message_text(_j)
    except Exception as e:
        st.error(f"Could not format as Markdown: {e}")
        return None


# ── LinkedIn draft generation (defined before tabs so it's available) ─────────

# D-178: the user picks per post. Medium answers in ~2 s; large reasons
# before answering (30-100 s, measured 16 Nov) — kept for the topics that
# deserve it, with a limit that no longer cuts it off.
LINKEDIN_MODELS = {
    "Standard": {"model": "mistral-medium-latest", "timeout": 45},
    "Thorough": {"model": "mistral-large-latest", "timeout": 180,
                 "reasoning_effort": "low"},
}


def _linkedin_model_choice(key: str) -> str:
    """The Standard / Thorough switch shown next to a Generate button."""
    return st.radio(
        "Model", list(LINKEDIN_MODELS), index=0, horizontal=True, key=key,
        help="Standard: Mistral Medium, a draft in a few seconds. "
             "Thorough: Mistral Large, reasons first — from 30 seconds to 2 minutes, "
             "for topics that need more care.",
    )


def _generate_linkedin_draft(item: dict, context: str = "regulatory",
                             choice: str = "Standard") -> str | None:
    """Generate a LinkedIn post draft from a regulatory or marketing item."""
    import os
    api_key = os.environ.get("MISTRAL_API_KEY", "")
    if not api_key:
        st.error("MISTRAL_API_KEY not set.")
        return None

    if context == "regulatory":
        system_prompt = """You are a content writer for RECOSA, an EU regulatory compliance platform for SMEs.
Write a LinkedIn post about this regulatory update. Tone: expert but accessible, concise, actionable.
Format:
- Hook sentence (grab attention)
- 2-3 key takeaways for SMEs (use emojis sparingly)
- Call to action mentioning RECOSA
- 3-5 relevant hashtags

Max 250 words. Write in English.
Plain text only: LinkedIn shows no Markdown. No asterisks, no # titles, no [links](url);
use line breaks, "•" for list items and emojis for emphasis. Hashtags at the end as #Word.
Write the company name exactly as RECOSA (it becomes a mention of the RECOSA page).
Do not add a source line or any link: they are added when the post is sent."""
    else:
        system_prompt = """You are a content writer for RECOSA, an EU regulatory compliance platform for SMEs.
Write a LinkedIn post inspired by this news item, from the perspective of an EU compliance expert.
Tone: thought leadership, concise, adds RECOSA's perspective.
Format:
- Hook sentence
- 2-3 key insights
- RECOSA angle (how this relates to what we help SMEs with)
- 3-5 relevant hashtags

Max 250 words. Write in English.
Plain text only: LinkedIn shows no Markdown. No asterisks, no # titles, no [links](url);
use line breaks, "•" for list items and emojis for emphasis. Hashtags at the end as #Word.
Write the company name exactly as RECOSA (it becomes a mention of the RECOSA page).
Do not add a source line or any link: they are added when the post is sent."""

    # D-208: the English title, so a French or Dutch source doesn't pull the
    # post into its language. The source line says the article's language.
    user_prompt = f"""TITLE: {alert_title(item)}
SUMMARY: {item.get('summary', '')}
SOURCE: {item.get('source', '')}

Write the LinkedIn post."""

    cfg = LINKEDIN_MODELS.get(choice, LINKEDIN_MODELS["Standard"])
    try:
        response = requests.post(
            "https://api.mistral.ai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": cfg["model"],
                "temperature": 0.7,
                **({"reasoning_effort": cfg["reasoning_effort"]}
                   if "reasoning_effort" in cfg else {}),
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_prompt},
                ],
                "max_tokens": 1200,
            },
            timeout=cfg["timeout"],
        )
        response.raise_for_status()
        _j = response.json()
        from database import log_mistral_usage
        log_mistral_usage(_j, "linkedin_draft")
        return message_text(_j)
    except Exception as e:
        st.error(f"Could not generate LinkedIn draft: {e}")
        return None


def _linkedin_draft_block(u: dict, context: str, table: str, prefix: str):
    """Generate / regenerate a LinkedIn draft and show it for editing.

    Returns the (possibly edited) draft text, or None if there is none yet.
    D-178: Regenerate, with the same Standard / Thorough choice, once a draft
    exists. The text area's value is set through session state, before it is
    drawn — the supported way to change a widget's content programmatically.
    """
    uid = u["id"]
    draft_key = f"{prefix}li_draft_{uid}"
    text_key = f"{prefix}li_text_{uid}"
    existing = st.session_state.get(draft_key) or u.get("linkedin_draft")

    if not existing:
        choice = _linkedin_model_choice(f"{prefix}li_model_{uid}")
        clicked = st.button("✍️ Generate LinkedIn draft", key=f"{prefix}li_{uid}",
                            use_container_width=True)
    else:
        col_m, col_b = st.columns([3, 1], vertical_alignment="bottom")
        with col_m:
            choice = _linkedin_model_choice(f"{prefix}li_remodel_{uid}")
        with col_b:
            clicked = st.button("🔄 Regenerate", key=f"{prefix}li_regen_{uid}",
                                use_container_width=True,
                                help="Writes a new draft and replaces the one below, "
                                     "including any edits made to it.")

    if clicked:
        with st.spinner("Generating..." if choice == "Standard"
                        else "Generating (Thorough, up to 2 min)..."):
            draft = _generate_linkedin_draft(u, context=context, choice=choice)
        if draft:
            save_linkedin_draft(uid, draft, table=table)
            st.session_state[draft_key] = draft
            st.session_state[text_key] = draft
            existing = draft

    if not existing:
        return None
    if text_key not in st.session_state:
        st.session_state[text_key] = existing
    return st.text_area("LinkedIn draft", height=150, key=text_key)


# ── Tabs ──────────────────────────────────────────────────────
tab_reg, tab_mkt, tab_opp, tab_sources, tab_runs = st.tabs([
    "📋 Regulatory Feed",
    "📣 Marketing Feed",
    "🎟️ Opportunities",
    "⚙️ Sources",
    "🕓 Run History",
])


# ═══════════════════════════════════════════════════════════════
# TAB 1 — REGULATORY FEED
# ═══════════════════════════════════════════════════════════════

with tab_reg:

    # ── Manual trigger ────────────────────────────────────────
    st.subheader("Manual trigger")
    col_btn, col_status = st.columns([1, 3])

    with col_btn:
        run_reg = st.button(
            "▶ Run Regulatory Monitoring",
            type="primary",
            use_container_width=True,
            key="run_regulatory",
        )

    if run_reg:
        import os
        api_key = os.environ.get("MISTRAL_API_KEY", "")
        if not api_key:
            st.error("MISTRAL_API_KEY not set in environment.")
        else:
            progress_box = st.empty()
            log_box      = st.empty()
            log_lines    = []

            def log(msg):
                log_lines.append(msg)
                log_box.code("\n".join(log_lines), language=None)

            with st.spinner("Running regulatory monitoring..."):
                try:
                    from monitor import run_monitoring
                    result = run_monitoring(triggered_by="manual")
                    log(f"DONE — Fetched: {result.get('fetched', 0)} | "
                        f"New: {result.get('saved', 0)} | "
                        f"Flagged: {result.get('flagged', 0)} | "
                        f"Duplicates: {result.get('skipped', 0)} | "
                        f"Errors: {result.get('errors', 0)}")
                    st.success(
                        f"Regulatory monitoring complete — "
                        f"{result.get('saved', 0)} new items saved"
                        + (f", {result.get('flagged', 0)} flagged for review"
                           if result.get('flagged') else "")
                        + "."
                    )
                    st.rerun()

                except Exception as e:
                    st.error(f"Monitor failed: {e}")

    st.divider()

    # ── Manual item entry ─────────────────────────────────────
    with st.expander("➕ Add item manually", expanded=False):
        st.caption(
            "For items the monitor didn't catch, or content you're entering "
            "by hand (e.g. a known gap in the feed). Saved as 'pending', same "
            "as monitor-detected items — goes through the normal approval flow."
        )
        with st.form("manual_reg_form", clear_on_submit=True):
            m_title = st.text_input("Title *")
            m_title_en = st.text_input(
                "English title (if the source isn't in English)",
                help="Shown in emails, the client app, LinkedIn and the Pulse (D-208).")
            col_m1, col_m2 = st.columns(2)
            with col_m1:
                m_source = st.text_input("Source *", placeholder="e.g. CCB")
                m_url = st.text_input("Source URL", placeholder="https://...")
                m_lang = st.selectbox("Language", ["en", "fr", "nl", "de", "es"])
            with col_m2:
                m_severity = st.selectbox("Severity", ["info", "important", "urgent"])
                m_regs_raw = st.text_input("Regulations (comma-separated)",
                                            placeholder="e.g. GDPR, NIS2")
                m_countries_raw = st.text_input("Countries (comma-separated)",
                                                 placeholder="e.g. EU, BE")
            m_summary = st.text_area("Summary *", height=100)
            m_action_required = st.checkbox("Action required")
            m_action_desc = st.text_input("Action description", disabled=not m_action_required)
            m_published_date = st.date_input("Published date", value=datetime.now(), max_value=datetime.now())

            m_submitted = st.form_submit_button("➕ Add item", type="primary")
            if m_submitted:
                if not m_title.strip() or not m_source.strip() or not m_summary.strip():
                    st.error("Title, source, and summary are required.")
                else:
                    regs = [r.strip() for r in m_regs_raw.split(",") if r.strip()]
                    countries = [c.strip() for c in m_countries_raw.split(",") if c.strip()]
                    manual_item = {
                        "source":             m_source.strip(),
                        "title":              m_title.strip(),
                        "title_en":           (m_title_en.strip() or None) if m_lang != "en" else None,
                        "summary":            m_summary.strip(),
                        "url":                m_url.strip() or None,
                        "regulations":        regs,
                        "countries":          countries or ["EU"],
                        "severity":           m_severity,
                        "action_required":    m_action_required,
                        "action_description": m_action_desc.strip() if m_action_required else "",
                        "language":           m_lang,
                        "published_at":       datetime.combine(
                                                   m_published_date, datetime.min.time()
                                               ).isoformat(),
                        "status":             "pending",
                    }
                    result = save_regulatory_update(manual_item)
                    if result:
                        st.success(f"Added — review it below in the pending queue.")
                        st.rerun()
                    else:
                        st.error("Could not add item (may be a duplicate URL, or a save error).")

    # ── Review queue ──────────────────────────────────────────
    st.subheader("Pending regulatory updates")

    status_filter = st.selectbox(
        "Filter by status",
        ["pending", "url_flagged", "approved", "rejected", "all"],
        index=0,
        key="reg_status_filter",
    )

    # D-174, 13 Nov: any status other than the one selected is otherwise
    # silently invisible — first found with url_flagged items, then again
    # with 20 approved items imported from dev while the filter sat on
    # "pending". General now: say what else is there, whatever it is.
    if status_filter != "all":
        _elsewhere = {s: len(load_regulatory_updates(status=s))
                      for s in ("pending", "url_flagged", "approved", "rejected") if s != status_filter}
        _elsewhere = {s: n for s, n in _elsewhere.items() if n}
        if _elsewhere:
            st.caption("Not shown by this filter: " +
                      ", ".join(f"{n} {s}" for s, n in _elsewhere.items()) +
                      " — switch to \"all\" to see everything.")

    updates = load_regulatory_updates(
        status=None if status_filter == "all" else status_filter
    )

    flash = st.session_state.pop("reg_email_flash", None)
    if flash:
        title, sent = flash
        if sent["sent"]:
            n = len(sent["sent"])
            st.success(f"📧 “{title}” emailed to {n} recipient{'s' if n != 1 else ''}: "
                       f"{', '.join(sent['sent'])}")
        for email, reason in sent["failed"]:
            st.error(f"📧 “{title}” not sent to {email}: {reason}")
        if sent["error"]:
            st.error(f"📧 “{title}” email failed: {sent['error']}")
        if sent.get("note"):
            st.warning(f"📧 “{title}”: {sent['note']}")

    if not updates:
        st.info("No regulatory updates found.")
    else:
        # BO review, 9 Nov: the shared table with bulk rejects (monitoring_queue).
        # A click or "Review" opens the item in a pop-up, with the same
        # controls as before: below a long table it went unnoticed.
        _sel = MQ.queue(updates, key="reg", found_field="detected_at",
                        reject=reject_regulatory_update)

        def _dispatch_summary(u):
            """D-220: who an approved alert reached, read back from
            client_alerts, so it stays on the item after the one-time
            message shown on approval (D-207) is gone."""
            admin = get_supabase_admin()
            rows = admin.table("client_alerts") \
                .select("user_id, email_sent") \
                .eq("update_id", u["id"]) \
                .execute().data or []
            matched = {r["user_id"] for r in rows}
            emailed = {r["user_id"] for r in rows if r.get("email_sent")}
            if not matched:
                st.caption("📧 Matched no client, so it was sent to no one.")
                return
            n_e, n_m = len(emailed), len(matched)
            if emailed:
                st.caption(f"📧 Emailed to {n_e} user{'s' if n_e != 1 else ''}"
                           + (f" (of {n_m} matched)" if n_e != n_m else ""))
            else:
                st.caption(f"📧 Not emailed · {n_m} user{'s' if n_m != 1 else ''} "
                           "matched (shown in the app)")
            if emailed:
                profiles = admin.table("profiles").select("email") \
                    .in_("id", list(emailed)).execute().data or []
                with st.popover("Recipients"):
                    for p in sorted(profiles, key=lambda p: p.get("email") or ""):
                        st.write(p.get("email") or "—")

        @st.dialog("Review a regulatory update", width="large")
        def _review_reg(u):
            severity_icon = {"urgent": "🔴", "important": "🟡", "info": "🔵"}.get(u.get("severity", "info"), "🔵")
            status_icon   = {"pending": "⏳", "url_flagged": "⚠️", "approved": "✅", "rejected": "❌"}.get(u.get("status", "pending"), "⏳")

            with st.expander(
                f"{severity_icon} {status_icon} "
                + (f"{u['alert_ref']} · " if u.get("alert_ref") else "")
                + f"{alert_title(u) or 'Untitled'} — {u.get('source', '')}",
                expanded=True
            ):
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    if alert_title(u) != (u.get("title") or ""):
                        st.caption(f"Original title: {u.get('title')}")
                    st.markdown(f"**Summary:** {u.get('summary', '—')}")
                    regs = ", ".join(u.get("regulations") or [])
                    countries = ", ".join(u.get("countries") or [])
                    lang = u.get("language", "en")
                    st.caption(f"Regulations: {regs} · Countries: {countries} · Language: {lang}")
                    if u.get("action_required"):
                        st.warning(f"⚡ Action required: {u.get('action_description', '')}")
                    if u.get("status") == "url_flagged":
                        st.error(f"⚠️ URL issue: {u.get('url_check_reason', 'unknown reason')}")
                    if (u.get("url") or "").startswith(("http://", "https://")):
                        st.markdown(f"[🔗 Source]({u['url']})")
                    elif u.get("url"):
                        st.caption(f"⚠️ Non-URL source value (not clickable): {u['url']}")
                    detected = u.get("detected_at", "")[:10] if u.get("detected_at") else "—"
                    st.caption(f"Detected: {detected}")

                with col_b:
                    if u.get("status") in ("pending", "url_flagged"):
                        if u.get("status") == "url_flagged":
                            st.error(f"⚠️ URL issue: {u.get('url_check_reason', 'unknown reason')}")

                        current_url = u.get("url") or ""
                        edited_url = st.text_input(
                            "Source URL (edit or clear to publish without a source link)",
                            value=current_url,
                            key=f"fix_url_{u['id']}",
                        )

                        # D-208: a French or Dutch source gets an English title,
                        # used in the email, the app, LinkedIn and the Pulse.
                        is_foreign = (u.get("language") or "en") != "en"
                        current_title_en = u.get("title_en") or ""
                        edited_title_en = st.text_input(
                            "English title", value=current_title_en,
                            key=f"title_en_{u['id']}",
                            help="The source is not in English: this title is shown instead "
                                 "of the original everywhere outside this page.",
                        ) if is_foreign else current_title_en

                        severity_choice = st.selectbox(
                            "Severity",
                            ["info", "important", "urgent"],
                            index=["info", "important", "urgent"].index(u.get("severity", "info")),
                            key=f"sev_{u['id']}",
                        )

                        fresh = freshness_status(u.get("published_at"))
                        if not fresh["is_fresh"]:
                            st.warning(f"⚠️ {fresh['reason']} — Pulse/alert options disabled below.")
                            override = st.checkbox(
                                "Publish/alert anyway (override freshness check)",
                                key=f"override_{u['id']}",
                            )
                        else:
                            override = True

                        controls_enabled = fresh["is_fresh"] or override

                        send_email = st.checkbox(
                            "Send email alert", key=f"email_{u['id']}",
                            disabled=not controls_enabled,
                        )
                        publish_pulse = st.checkbox(
                            "Publish to Compliance Pulse", key=f"pulse_{u['id']}",
                            disabled=not controls_enabled,
                        )

                        col_approve, col_reject = st.columns(2)
                        with col_approve:
                            if st.button("✅ Approve", key=f"approve_{u['id']}", use_container_width=True):
                                user_id = st.session_state.get("user_id", "admin")

                                new_url = edited_url.strip()
                                if new_url != current_url:
                                    get_supabase_admin().table("regulatory_updates").update(
                                        {"url": new_url or None}
                                    ).eq("id", u["id"]).execute()
                                    # Ingestion below reads u, so it must see the corrected URL
                                    u["url"] = new_url or None
                                new_title_en = edited_title_en.strip()
                                if new_title_en != current_title_en:
                                    get_supabase_admin().table("regulatory_updates").update(
                                        {"title_en": new_title_en or None}
                                    ).eq("id", u["id"]).execute()
                                    u["title_en"] = new_title_en or None
                                if u.get("status") == "url_flagged":
                                    get_supabase_admin().table("regulatory_updates").update(
                                        {"status": "pending"}
                                    ).eq("id", u["id"]).execute()

                                approve_regulatory_update(u["id"], user_id, severity_choice, send_email and controls_enabled)
                                if publish_pulse and controls_enabled:
                                    get_supabase_admin().table("regulatory_updates").update(
                                        {"published_to_pulse": True}
                                    ).eq("id", u["id"]).execute()
                                create_client_alerts(u["id"], u)
                                if send_email and controls_enabled:
                                    u["severity"] = severity_choice
                                    sent = send_regulatory_alert(u)
                                    # Shown above the list after the rerun, since
                                    # this expander comes back collapsed.
                                    st.session_state["reg_email_flash"] = (alert_title(u), sent)
                                # Ingest to Qdrant — always happens regardless of
                                # freshness, since old-but-valid content is still
                                # useful in the knowledge base
                                result = ingest_alert_to_qdrant(u)
                                if result.get("success"):
                                    mark_alert_ingested(u["id"], result["chunks_ingested"])
                                    st.rerun()
                                else:
                                    st.error(f"Approved, but KB ingestion failed: {result.get('error')}")
                        with col_reject:
                            if st.button("❌ Reject", key=f"reject_{u['id']}", use_container_width=True):
                                reject_regulatory_update(u["id"])
                                st.rerun()

                    elif u.get("status") == "approved":
                        st.success("Approved")
                        kb = "✅" if u.get("kb_ingested") else "⏳"
                        st.caption(f"KB ingested: {kb}")
                        _dispatch_summary(u)

                        # ── Publish-to-Pulse edit/unpublish toggle ──────
                        current_pulse = u.get("published_to_pulse", False)
                        new_pulse = st.checkbox(
                            "Published to Compliance Pulse",
                            value=current_pulse,
                            key=f"pulse_edit_{u['id']}",
                        )
                        if new_pulse != current_pulse:
                            if st.button(
                                "💾 Update Pulse status",
                                key=f"pulse_save_{u['id']}",
                                use_container_width=True,
                            ):
                                get_supabase_admin().table("regulatory_updates").update(
                                    {"published_to_pulse": new_pulse}
                                ).eq("id", u["id"]).execute()
                                st.success(
                                    "Published to Pulse." if new_pulse else "Unpublished from Pulse."
                                )
                                st.rerun()

                        # LinkedIn draft: generate, regenerate, edit (D-178)
                        _li = _linkedin_draft_block(u, "regulatory", "regulatory_updates", "")
                        if _li is not None:
                            # S57: queue, schedule or save as an Idea in Buffer.
                            from buffer_view import render_send
                            render_send(u, "regulatory_updates", _li, None)

                    else:
                        st.error("Rejected")

        if _sel:
            _review_reg(_sel)


# ═══════════════════════════════════════════════════════════════
# TAB 2 — MARKETING FEED
# ═══════════════════════════════════════════════════════════════

with tab_mkt:

    # ── Manual trigger ────────────────────────────────────────
    st.subheader("Manual trigger")
    col_btn2, col_status2 = st.columns([1, 3])

    with col_btn2:
        run_mkt = st.button(
            "▶ Run Marketing Monitoring",
            type="primary",
            use_container_width=True,
            key="run_marketing",
        )

    if run_mkt:
        with st.spinner("Running marketing monitoring — this may take a minute..."):
            try:
                from monitor_marketing import run_marketing_monitoring
                result = run_marketing_monitoring(triggered_by="manual")
                st.success(
                    f"Marketing monitoring complete — "
                    f"{result.get('saved', 0)} new items saved"
                    + (f", {result.get('flagged', 0)} flagged for review"
                       if result.get('flagged') else "")
                    + f", {result.get('skipped', 0)} duplicates."
                )
                st.rerun()
            except Exception as e:
                st.error(f"Monitor failed: {e}")

    st.divider()

    # ── Manual item entry ─────────────────────────────────────
    with st.expander("➕ Add article/item manually", expanded=False):
        st.caption(
            "For RECOSA-authored articles/opinion pieces, or third-party items "
            "the monitor didn't catch. Saved as 'pending' — goes through the "
            "normal approval flow, including the Publish-to-Pulse checkbox."
        )

        # Clear fields BEFORE the widgets below are created, if the previous
        # run flagged a successful save. Streamlit doesn't allow overwriting
        # a widget's session-state value in the same run where that widget
        # was already instantiated — so the reset has to happen here, on the
        # run *after* save, before these widgets render at all.
        if st.session_state.get("m2_clear_form"):
            for _k in ("m2_title", "m2_source", "m2_category", "m2_url",
                        "m2_summary", "m2_slug_input", "m2_body_plain",
                        "m2_body_md_edit"):
                st.session_state[_k] = ""
            st.session_state["m2_clear_form"] = False

        m2_title = st.text_input("Title *", key="m2_title")

        # Auto-suggest the slug into the widget's OWN session-state key
        # (m2_slug_input) before it's created — writing to a separate key
        # doesn't work once a widget has been rendered, since the widget's
        # displayed value is then controlled solely by its own key.
        if m2_title and not st.session_state.get("m2_slug_input"):
            st.session_state["m2_slug_input"] = slugify(m2_title)

        col_m2a, col_m2b = st.columns(2)
        with col_m2a:
            m2_source = st.text_input("Source *", value="RECOSA",
                                        help="Use 'RECOSA' for your own authored pieces.",
                                        key="m2_source")
            m2_category = st.text_input("Category", placeholder="e.g. GDPR, NIS2, EU AI Act",
                                          key="m2_category")
            m2_lang = st.selectbox("Language", ["en", "fr", "nl", "de", "es"], key="m2_lang")
        with col_m2b:
            m2_severity = st.selectbox("Severity", ["info", "important", "urgent"], key="m2_severity")
            m2_url = st.text_input("External source URL (leave blank for RECOSA-authored pieces)",
                                     key="m2_url")
            m2_published_date = st.date_input("Published date", value=datetime.now(), max_value=datetime.now(), key="m2_pubdate")

        m2_summary = st.text_area("Card summary (2-3 sentences) *", height=80, key="m2_summary")

        st.markdown("**Full article (optional)** — fills the detail page at recosa.eu/pulse/{slug}")
        col_m2c, col_m2d = st.columns([4, 1])
        with col_m2c:
            m2_slug = st.text_input(
                "URL slug", key="m2_slug_input",
                help="Auto-suggested from the title above — edit freely.",
            )
        with col_m2d:
            st.write("")  # vertical spacer to align button with input
            if st.button("↻ Regenerate", key="m2_regen_slug"):
                st.session_state["m2_slug_input"] = slugify(m2_title)
                st.rerun()
        m2_body_plain = st.text_area(
            "Article body — write normally, no formatting needed",
            height=180, key="m2_body_plain",
            placeholder="Just write it like an email or a normal document. "
                        "Click 'Format as Markdown' below to add headers, "
                        "bold, and lists automatically.",
        )

        if st.button("✨ Format as Markdown", key="m2_format_btn"):
            if not m2_body_plain.strip():
                st.warning("Write the article text above first.")
            else:
                with st.spinner("Formatting..."):
                    formatted = _format_as_markdown(m2_body_plain, m2_title)
                    if formatted:
                        st.session_state["m2_body_md_edit"] = formatted

        if st.session_state.get("m2_body_md_edit"):
            st.markdown("**Formatted Markdown** — review and edit before saving")
            m2_body = st.text_area(
                "Formatted Markdown", height=220, key="m2_body_md_edit",
                label_visibility="collapsed",
            )
            with st.expander("👁️ Preview rendered layout", expanded=True):
                st.markdown(m2_body)
        else:
            m2_body = ""

        if st.button("➕ Add article/item", type="primary", key="m2_submit"):
            if not m2_title.strip() or not m2_source.strip() or not m2_summary.strip():
                st.error("Title, source, and card summary are required.")
            else:
                final_slug = m2_slug.strip() or None
                slug_ok = True
                if final_slug:
                    existing = get_supabase_admin().table("marketing_updates") \
                        .select("id").eq("slug", final_slug).execute()
                    if existing.data:
                        slug_ok = False
                        st.error(f"Slug '{final_slug}' is already in use.")

                if slug_ok:
                    manual_item = {
                        "source":       m2_source.strip(),
                        "title":        m2_title.strip(),
                        "summary":      m2_summary.strip(),
                        "url":          m2_url.strip() or None,
                        "category":     m2_category.strip() or "Policy",
                        "severity":     m2_severity,
                        "language":     m2_lang,
                        "body_content": m2_body.strip() or None,
                        "slug":         final_slug,
                        "published_at": datetime.combine(
                                             m2_published_date, datetime.min.time()
                                         ).isoformat(),
                        "status":       "pending",
                    }
                    result = save_marketing_update(manual_item)
                    if result:
                        st.success("Added — review it below in the pending queue.")
                        st.session_state["m2_clear_form"] = True
                        st.rerun()
                    else:
                        st.error(
                            "Could not add item — likely a duplicate URL, or (if url "
                            "was left blank) check that the 'url DROP NOT NULL' "
                            "migration has been applied to marketing_updates."
                        )

    # ── Marketing review feed ─────────────────────────────────
    st.subheader("Pending marketing items")

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        mkt_status = st.selectbox(
            "Filter by status",
            ["pending", "url_flagged", "approved", "rejected", "all"],
            index=0,
            key="mkt_status_filter",
        )
    with col_f2:
        # Get unique categories from sources
        mkt_sources = load_monitoring_sources(monitor_type="marketing")
        categories = ["all"] + sorted(set(s.get("category", "") for s in mkt_sources if s.get("category")))
        mkt_category = st.selectbox("Filter by category", categories, key="mkt_cat_filter")

    # D-174: same trap as regulatory's queue above — any other status is
    # otherwise silently invisible, whatever filter is selected.
    if mkt_status != "all":
        _elsewhere = {s: len(load_marketing_updates(status=s))
                      for s in ("pending", "url_flagged", "approved", "rejected") if s != mkt_status}
        _elsewhere = {s: n for s, n in _elsewhere.items() if n}
        if _elsewhere:
            st.caption("Not shown by this filter: " +
                      ", ".join(f"{n} {s}" for s, n in _elsewhere.items()) +
                      " — switch to \"all\" to see everything.")

    mkt_updates = load_marketing_updates(
        status=None if mkt_status == "all" else mkt_status,
        category=None if mkt_category == "all" else mkt_category,
    )

    if not mkt_updates:
        st.info("No marketing updates found.")
    else:
        # D-233: the regulatory items these finds repeat (set by the monitor).
        _cov_ids = sorted({u["covered_by"] for u in mkt_updates if u.get("covered_by")})
        _cov_rows = {}
        if _cov_ids:
            try:
                _cov_rows = {r["id"]: r for r in get_supabase_admin().table("regulatory_updates")
                             .select("id, title, source, status, published_to_pulse")
                             .in_("id", _cov_ids).execute().data or []}
            except Exception:
                _cov_rows = {}
        mkt_covered = {u["id"]: _cov_rows[u["covered_by"]] for u in mkt_updates
                       if u.get("covered_by") in _cov_rows}

        _msel = MQ.queue(mkt_updates, key="mkt", found_field="created_at",
                         reject=reject_marketing_update, category=True, covered=mkt_covered)

        @st.dialog("Review a marketing item", width="large")
        def _review_mkt(u):
            severity_icon = {"urgent": "🔴", "important": "🟡", "info": "🔵"}.get(u.get("severity", "info"), "🔵")
            status_icon   = {"pending": "⏳", "url_flagged": "⚠️", "approved": "✅", "rejected": "❌"}.get(u.get("status", "pending"), "⏳")
            cat_badge     = f"[{u.get('category', '')}] " if u.get("category") else ""

            with st.expander(
                f"{severity_icon} {status_icon} {cat_badge}{u.get('title', 'Untitled')} — {u.get('source', '')}",
                expanded=True,
            ):
                col_a, col_b = st.columns([3, 1])
                with col_a:
                    st.markdown(f"**Summary:** {u.get('summary', '—')}")
                    if u.get("relevance_reason"):
                        st.caption(f"💡 Relevance: {u['relevance_reason']}")
                    _cov = mkt_covered.get(u["id"])
                    if _cov:
                        _cov_state = {"approved": "approved", "pending": "pending",
                                      "url_flagged": "pending, link flagged"}.get(_cov.get("status"), _cov.get("status") or "")
                        if _cov.get("published_to_pulse"):
                            _cov_state += ", on the Compliance Pulse"
                        st.warning(f"📋 Already in the regulatory feed: **{_cov.get('title') or ''}** "
                                   f"— {_cov.get('source') or ''} ({_cov_state}). Publishing this to "
                                   "the Pulse would show the story twice; it can still be used for LinkedIn.")
                    lang = u.get("language", "en")
                    st.caption(f"Language: {lang}")
                    if u.get("status") == "url_flagged":
                        st.error(f"⚠️ URL issue: {u.get('url_check_reason', 'unknown reason')}")
                    if (u.get("url") or "").startswith(("http://", "https://")):
                        st.markdown(f"[🔗 Source]({u['url']})")
                    elif u.get("url"):
                        st.caption(f"⚠️ Non-URL source value (not clickable): {u['url']}")
                    created = u.get("created_at", "")[:10] if u.get("created_at") else "—"
                    st.caption(f"Detected: {created}")

                with col_b:
                    if u.get("status") in ("pending", "url_flagged"):
                        if u.get("status") == "url_flagged":
                            st.error(f"⚠️ URL issue: {u.get('url_check_reason', 'unknown reason')}")

                        mkt_current_url = u.get("url") or ""
                        mkt_edited_url = st.text_input(
                            "Source URL (edit or clear to publish without a source link)",
                            value=mkt_current_url,
                            key=f"mkt_fix_url_{u['id']}",
                        )

                        fresh = freshness_status(u.get("published_at") or u.get("created_at"))
                        if not fresh["is_fresh"]:
                            st.warning(f"⚠️ {fresh['reason']} — Pulse publishing disabled below.")
                            mkt_override = st.checkbox(
                                "Publish anyway (override freshness check)",
                                key=f"mkt_override_{u['id']}",
                            )
                        else:
                            mkt_override = True

                        mkt_controls_enabled = fresh["is_fresh"] or mkt_override

                        publish_pulse = st.checkbox(
                            "Publish to Compliance Pulse", key=f"mkt_pulse_{u['id']}",
                            disabled=not mkt_controls_enabled,
                        )

                        col_a2, col_r2 = st.columns(2)
                        with col_a2:
                            if st.button("✅ Approve", key=f"mkt_approve_{u['id']}", use_container_width=True):
                                mkt_new_url = mkt_edited_url.strip()
                                if mkt_new_url != mkt_current_url:
                                    get_supabase_admin().table("marketing_updates").update(
                                        {"url": mkt_new_url or None}
                                    ).eq("id", u["id"]).execute()
                                if u.get("status") == "url_flagged":
                                    get_supabase_admin().table("marketing_updates").update(
                                        {"status": "pending"}
                                    ).eq("id", u["id"]).execute()

                                approve_marketing_update(
                                    u["id"],
                                    publish_to_pulse=publish_pulse and mkt_controls_enabled,
                                )
                                st.rerun()
                        with col_r2:
                            if st.button("❌ Reject", key=f"mkt_reject_{u['id']}", use_container_width=True):
                                reject_marketing_update(u["id"])
                                st.rerun()

                    elif u.get("status") == "approved":
                        st.success("Approved")

                        # ── Publish-to-Pulse edit/unpublish toggle ──────
                        mkt_current_pulse = u.get("published_to_pulse", False)
                        mkt_new_pulse = st.checkbox(
                            "Published to Compliance Pulse",
                            value=mkt_current_pulse,
                            key=f"mkt_pulse_edit_{u['id']}",
                        )
                        if mkt_new_pulse != mkt_current_pulse:
                            if st.button(
                                "💾 Update Pulse status",
                                key=f"mkt_pulse_save_{u['id']}",
                                use_container_width=True,
                            ):
                                get_supabase_admin().table("marketing_updates").update(
                                    {"published_to_pulse": mkt_new_pulse}
                                ).eq("id", u["id"]).execute()
                                st.success(
                                    "Published to Pulse." if mkt_new_pulse else "Unpublished from Pulse."
                                )
                                st.rerun()

                        st.divider()

                        # ── Article detail-page fields ──────────────────
                        # Only relevant for RECOSA-authored pieces that
                        # should get their own /pulse/{slug} page rather
                        # than just a card teaser with a dead "Read more".
                        st.markdown("**Full article (optional)**")
                        st.caption(
                            "Fill in to give this item its own detail page at "
                            "recosa.eu/pulse/{slug}. Leave blank to keep it as a "
                            "card-only teaser with no 'Read more' link."
                        )

                        slug_state_key = f"mkt_slug_suggested_{u['id']}"
                        if slug_state_key not in st.session_state:
                            st.session_state[slug_state_key] = u.get("slug") or slugify(u.get("title", ""))

                        edited_slug = st.text_input(
                            "URL slug",
                            value=st.session_state[slug_state_key],
                            key=f"mkt_slug_input_{u['id']}",
                            help="Used in the article URL: recosa.eu/pulse/{slug}",
                        )
                        if st.button("↻ Regenerate slug from title", key=f"mkt_regen_slug_{u['id']}"):
                            st.session_state[slug_state_key] = slugify(u.get("title", ""))
                            st.rerun()

                        edited_body = st.text_area(
                            "Article body (Markdown)",
                            value=u.get("body_content") or "",
                            height=200,
                            key=f"mkt_body_{u['id']}",
                        )

                        lang_options = ["en", "fr", "nl", "de", "es"]
                        current_lang = u.get("language", "en")
                        edited_lang = st.selectbox(
                            "Language",
                            lang_options,
                            index=lang_options.index(current_lang) if current_lang in lang_options else 0,
                            key=f"mkt_lang_{u['id']}",
                        )

                        if st.button("💾 Save article content", key=f"mkt_save_article_{u['id']}"):
                            final_slug = edited_slug.strip() or None
                            save_fields = {
                                "body_content": edited_body.strip() or None,
                                "language": edited_lang,
                            }
                            if final_slug:
                                # Check uniqueness (excluding this item itself)
                                existing = get_supabase_admin().table("marketing_updates") \
                                    .select("id").eq("slug", final_slug).execute()
                                conflict = any(row["id"] != u["id"] for row in (existing.data or []))
                                if conflict:
                                    st.error(f"Slug '{final_slug}' is already in use by another item.")
                                else:
                                    save_fields["slug"] = final_slug
                                    get_supabase_admin().table("marketing_updates").update(
                                        save_fields
                                    ).eq("id", u["id"]).execute()
                                    st.success("Article content saved.")
                                    st.rerun()
                            else:
                                get_supabase_admin().table("marketing_updates").update(
                                    save_fields
                                ).eq("id", u["id"]).execute()
                                st.success("Article content saved.")
                                st.rerun()

                        st.divider()

                        # LinkedIn draft: generate, regenerate, edit (D-178)
                        _li = _linkedin_draft_block(u, "marketing", "marketing_updates", "mkt_")
                        if _li is not None:
                            from buffer_view import render_send
                            render_send(u, "marketing_updates", _li, None)
                    else:
                        st.error("Rejected")

        if _msel:
            _review_mkt(_msel)


# ═══════════════════════════════════════════════════════════════
# TAB 3 — SOURCES
# ═══════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════
# TAB — OPPORTUNITIES (D-228)
# ═══════════════════════════════════════════════════════════════

with tab_opp:
    import opportunities_view
    opportunities_view.render(get_supabase_admin())


with tab_sources:
    st.subheader("Monitoring sources")
    st.caption("Add, remove, or toggle sources for regulatory, marketing and opportunities monitoring. Changes take effect on the next run.")

    source_type_tab = st.radio(
        "Show",
        ["Regulatory", "Marketing", "Opportunities"],
        horizontal=True,
        key="source_type_tab",
    )
    monitor_type_key = source_type_tab.lower()

    sources = load_monitoring_sources(monitor_type=monitor_type_key)

    # ── Existing sources ──────────────────────────────────────
    if not sources:
        st.info(f"No {source_type_tab.lower()} sources configured yet.")
    else:
        # The shared table (BO review 9 Nov): a source's ⋮ menu switches it
        # on or off, or deletes it (with a confirmation).
        _src_by_id = {s["id"]: s for s in sources}
        _s_hit = tv.table(
            [{"id": s["id"], "cells": {
                "name": s["name"], "url": s.get("url") or s.get("query"),
                "type": (s.get("fetch_type") or "rss").upper(), "cat": s.get("category"),
                "active": "🟢 Active" if s.get("active", True) else "⚫ Off",
            }, "actions": [
                {"id": "toggle", "label": "Switch off" if s.get("active", True) else "Switch on",
                 "icon": "⏸️" if s.get("active", True) else "▶️"},
                {"id": "delete", "label": "Delete", "icon": "🗑️", "danger": True},
            ]} for s in sources],
            [{"key": "name", "label": "Source"}, {"key": "url", "label": "Address or query"},
             {"key": "type", "label": "Type"}, {"key": "cat", "label": "Category"},
             {"key": "active", "label": "Status"}],
            key=f"mon_sources_{monitor_type_key}", sort=("name", "asc"))

        @st.dialog("Delete a source")
        def _delete_source_dialog(s):
            st.warning(f"**{s['name']}** will no longer be monitored, and its settings are "
                       "removed. Items it already found stay in the queue. To pause it "
                       "instead, switch it off.")
            if st.button("🗑️ Delete the source", type="primary"):
                delete_monitoring_source(s["id"])
                st.rerun()

        if _s_hit and _s_hit["row"] in _src_by_id:
            _s = _src_by_id[_s_hit["row"]]
            if _s_hit["action"] == "toggle":
                update_monitoring_source(_s["id"], {"active": not _s.get("active", True)})
                st.rerun()
            elif _s_hit["action"] == "delete":
                _delete_source_dialog(_s)

    st.divider()

    # ── Add new source ────────────────────────────────────────
    st.subheader("Add new source")
    with st.form("add_source_form", clear_on_submit=True):
        col1, col2 = st.columns(2)
        with col1:
            new_name = st.text_input("Name *", placeholder="e.g. Euractiv Tech")
            new_url  = st.text_input("URL *", placeholder="https://...")
            new_cat  = st.text_input("Category", placeholder="e.g. Policy, Press, Competition")
        with col2:
            new_fetch_type    = st.selectbox("Fetch type", ["search", "rss", "scrape"])
            _mtypes = ["regulatory", "marketing", "opportunities"]
            new_monitor_type  = st.selectbox("Monitor type", _mtypes,
                                              index=_mtypes.index(monitor_type_key))
            if new_fetch_type == "search":
                new_query = st.text_input("Search query *",
                                           placeholder="e.g. GDPR enforcement fine Belgium 2026")
                new_keywords_raw  = ""
            else:
                new_query         = ""
                new_keywords_raw  = st.text_input("Filter keywords (comma-separated)",
                                                   placeholder="e.g. GDPR, NIS2, compliance")
            if new_monitor_type == "regulatory":
                new_regs_raw  = st.text_input("Regulations (comma-separated)",
                                               placeholder="e.g. GDPR, NIS2, EU_AI_ACT")
                new_countries_raw = st.text_input("Countries (comma-separated)",
                                                   placeholder="e.g. EU, BE, FR")
            else:
                new_regs_raw      = ""
                new_countries_raw = ""

        submitted = st.form_submit_button("➕ Add source", type="primary")
        if submitted:
            if not new_name:
                st.error("Name is required.")
            elif new_fetch_type == "search" and not new_query.strip():
                st.error("Search query is required for search-type sources.")
            elif new_fetch_type in ("rss", "scrape") and not new_url.strip():
                st.error("URL is required for RSS and scrape sources.")
            else:
                keywords  = [k.strip() for k in new_keywords_raw.split(",") if k.strip()]
                regs      = [r.strip() for r in new_regs_raw.split(",") if r.strip()]
                countries = [c.strip() for c in new_countries_raw.split(",") if c.strip()]
                result = save_monitoring_source({
                    "name":            new_name.strip(),
                    "url":             new_url.strip() if new_url.strip() else None,
                    "fetch_type":      new_fetch_type,
                    "monitor_type":    new_monitor_type,
                    "category":        new_cat.strip(),
                    "query":           new_query.strip() if new_query.strip() else None,
                    "filter_keywords": keywords,
                    "regulations":     regs,
                    "countries":       countries,
                    "active":          True,
                })
                if result:
                    st.success(f"Source '{new_name}' added.")
                    st.rerun()
                else:
                    st.error("Could not add source. Check the URL and try again.")


# ═══════════════════════════════════════════════════════════════
# TAB 4 — RUN HISTORY
# ═══════════════════════════════════════════════════════════════

with tab_runs:
    st.subheader("Run history")

    col_r1, col_r2 = st.columns(2)
    with col_r1:
        run_type_filter = st.selectbox(
            "Monitor type",
            ["all", "regulatory", "marketing", "opportunities", "audit"],
            key="run_type_filter",
        )
    with col_r2:
        if st.button("🔄 Refresh", key="refresh_runs"):
            st.rerun()

    runs = load_monitor_runs(
        monitor_type=None if run_type_filter == "all" else run_type_filter,
        limit=30,
    )

    if not runs:
        st.info("No runs recorded yet.")
    else:
        # The shared table (BO review 9 Nov): one row per run; click it for
        # the breakdown in a pop-up. It replaced one expander per run.
        def _run_facts(run):
            status_icon = {"completed": "✅", "running": "⏳", "failed": "❌"}.get(run.get("status", ""), "❓")
            trigger_icon = "🤖" if run.get("triggered_by") == "cron" else "👤"
            try:
                from zoneinfo import ZoneInfo
                from datetime import datetime as _dt
                raw_ts = run.get("started_at", "")
                if raw_ts:
                    utc_dt = _dt.fromisoformat(raw_ts.replace("Z", "+00:00"))
                    started = utc_dt.astimezone(ZoneInfo("Europe/Brussels")).strftime("%Y-%m-%d %H:%M")
                else:
                    started = "—"
            except Exception:
                started = run.get("started_at", "")[:16].replace("T", " ") if run.get("started_at") else "—"
            # 0 s is a real duration (an audit run with nothing due), not a
            # missing one: only None means the run never recorded its end.
            duration = (f"{run['duration_seconds']}s"
                        if run.get("duration_seconds") is not None else "—")
            monitor_label = run.get("monitor_type", "").capitalize()
            source_stats = run.get("source_stats") or []
            flagged_total = sum(stat.get("flagged", 0) for stat in source_stats)
            fetched = run.get("total_fetched") or 0
            saved = run.get("total_saved") or 0
            dupes = run.get("total_skipped") or 0
            # What the analysis judged off-topic: neither saved, flagged nor a
            # duplicate. Without it, "Fetched 6, Saved 0" read as a failure.
            not_relevant = max(fetched - saved - flagged_total - dupes, 0)

            # The outcome in the title, so the list answers "did it find
            # anything?" without opening each run (28 Oct 2026).
            if run.get("monitor_type") == "audit":
                outcome = (f"{saved} audit{'s' if saved != 1 else ''} run" if saved
                           else "nothing due" if not fetched
                           else f"{fetched} checked, none due")
            else:
                found = saved + flagged_total
                outcome = (f"{found} new" + (f", {flagged_total} with a link to check"
                                             if flagged_total else "")
                           if found else "nothing new")


            return dict(status_icon=status_icon, trigger_icon=trigger_icon, started=started,
                        duration=duration, monitor_label=monitor_label,
                        source_stats=source_stats, flagged_total=flagged_total,
                        fetched=fetched, saved=saved, dupes=dupes,
                        not_relevant=not_relevant, outcome=outcome)

        @st.dialog("Monitoring run", width="large")
        def _run_dialog(run):
            _f = _run_facts(run)
            source_stats, flagged_total = _f["source_stats"], _f["flagged_total"]
            fetched, saved, dupes, not_relevant = (_f["fetched"], _f["saved"], _f["dupes"],
                                                   _f["not_relevant"])
            st.caption(f"{_f['status_icon']} {_f['trigger_icon']} {_f['monitor_label']} — "
                       f"{_f['started']} ({_f['duration']}) · {_f['outcome']}")

            if run.get("monitor_type") == "audit":
                # monitor_audits.py reuses the counters: fetched = scheduled
                # audits checked, saved = audits run, skipped = not yet due.
                col_s1, col_s2, col_s3, col_s4 = st.columns(4)
                col_s1.metric("Checked",  run.get("total_fetched", 0))
                col_s2.metric("Run",      run.get("total_saved", 0))
                col_s3.metric("Not due",  run.get("total_skipped", 0))
                col_s4.metric("Errors",   run.get("total_errors", 0))
            else:
                col_s1, col_s2, col_s3, col_s4, col_s5, col_s6 = st.columns(6)
                col_s1.metric("Fetched",      fetched)
                col_s2.metric("Saved",        saved)
                col_s3.metric("Flagged",      flagged_total,
                              help="Saved with a link to check: in the queue "
                                   "under the url_flagged filter.")
                col_s4.metric("Duplicates",   dupes)
                col_s5.metric("Not relevant", not_relevant,
                              help="Fetched, then judged off-topic by the analysis "
                                   "(or could not be analysed).")
                col_s6.metric("Errors",       run.get("total_errors", 0))

            token_usage = run.get("token_usage") or {}
            if token_usage:
                st.caption(
                    f"Tokens: {token_usage.get('input', 0)} in / "
                    f"{token_usage.get('output', 0)} out — "
                    f"${token_usage.get('cost_usd', 0):.4f}"
                )

            if run.get("error_message"):
                st.error(run["error_message"])

            if source_stats and run.get("monitor_type") == "audit":
                # Audit entries are per domain: {domain, score, risk_level}
                # or {domain, error}, not the monitors' per-source counts.
                st.markdown("**Per-domain breakdown:**")
                for stat in source_stats:
                    domain = stat.get("domain", "—")
                    if stat.get("error"):
                        st.caption(f"🔴 {domain}: error: {str(stat['error'])[:80]}")
                    else:
                        st.caption(f"🟢 {domain}: score {stat.get('score', '—')}/100, "
                                   f"{stat.get('risk_level', '—')} risk")
            elif source_stats:
                st.markdown("**Per-source breakdown:**")
                for stat in source_stats:
                    fetched = stat.get("fetched", 0)
                    saved   = stat.get("saved", 0)
                    skipped = stat.get("skipped", 0)
                    flagged = stat.get("flagged", 0)
                    error   = stat.get("error")

                    flagged_suffix = f" / {flagged} flagged ⚠️" if flagged else ""

                    if error:
                        icon = "🔴"
                        detail = f"error: {error[:60]}"
                    elif saved > 0 or flagged > 0:
                        icon = "🟢"
                        detail = f"{fetched} fetched / {saved} new / {skipped} duplicates{flagged_suffix}"
                    elif fetched > 0:
                        icon = "🟡"
                        detail = f"{fetched} fetched / 0 new (all duplicates)"
                    else:
                        icon = "🔴"
                        detail = "0 fetched"

                    st.caption(f"{icon} {stat['name']}: {detail}")


        _runs_by_id = {r["id"]: r for r in runs}
        _r_rows = []
        for run in runs:
            _f = _run_facts(run)
            _cost = (run.get("token_usage") or {}).get("cost_usd")
            _r_rows.append({"id": run["id"], "cells": {
                "status": f"{_f['status_icon']} {(run.get('status') or '').capitalize()}",
                "by": f"{_f['trigger_icon']} {'Scheduled' if run.get('triggered_by') == 'cron' else 'By hand'}",
                "type": _f["monitor_label"], "started": run.get("started_at"),
                "duration": (_f["duration"], run.get("duration_seconds")),
                "outcome": _f["outcome"],
                "errors": run.get("total_errors") or 0,
                "cost": (f"${_cost:.4f}" if _cost else None, _cost or 0),
            }, "actions": [{"id": "open", "label": "Breakdown", "icon": "📂"}]})
        _r_hit = tv.table(_r_rows, [
            {"key": "status", "label": "Status"}, {"key": "by", "label": "Run"},
            {"key": "type", "label": "Monitor"},
            {"key": "started", "label": "Started", "kind": "datetime"},
            {"key": "duration", "label": "Took"}, {"key": "outcome", "label": "Outcome"},
            {"key": "errors", "label": "Errors", "kind": "number"},
            {"key": "cost", "label": "AI cost"},
        ], key="mon_runs", sort=("started", "desc"))
        if _r_hit and _r_hit["row"] in _runs_by_id:
            _run_dialog(_runs_by_id[_r_hit["row"]])
