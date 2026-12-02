import os
import uuid
from datetime import datetime, timedelta, timezone

# utcnow() returns a NAIVE datetime that claims to be UTC without saying so.
# Written to a timestamptz column with no offset, Postgres interprets it as the
# connection's timezone — so a 17:04 UTC event was stored, and displayed, as
# 17:04 local when Brussels was on 19:04. now(timezone.utc) carries the offset
# and is unambiguous. Rows written before this fix cannot be reliably
# corrected: the offset they were meant to carry was never recorded.
from supabase import create_client, Client
from postgrest.exceptions import APIError

import readonly as _readonly   # D-215

# S54: a read-only person's change is refused by the database with 42501
# ("new row violates row-level security policy for table ...", or the delete
# trigger's own sentence). Pages show errors as f"Could not save: {e}", so
# the plain sentence is given here, once, rather than at every one of them.
READ_ONLY_MESSAGE = ("you have read-only access to this company, so changes are "
                     "not saved. Ask an admin of the company if you need to edit.")
_api_error_str = APIError.__str__


def _api_error_plain(self) -> str:
    if getattr(self, "code", None) == "42501":
        return READ_ONLY_MESSAGE
    return _api_error_str(self)


APIError.__str__ = _api_error_plain

# Lazy Streamlit import — only available in Streamlit UI context.
# GitHub Actions cron scripts must not trigger this import.
def _st():
    import streamlit as st
    return st

SYSTEM_USER_ID = "00000000-0000-0000-0000-000000000000"


def get_supabase() -> Client:
    # Pass the user's session token so RLS policies are applied correctly
    token = _st().session_state.get("access_token")
    # One client per browser session and token, reused (26 Oct, audit batch
    # 2). A new client per call opened a new HTTPS connection per query —
    # about a second each from Belgium, 17 s for the action plan's ~15 reads.
    # Keyed on the token, so a refreshed token gets a fresh client.
    try:
        cached = _st().session_state.get("_sb_client")
        if cached and cached[0] == token:
            return _readonly.wrap(cached[1])
    except Exception:
        cached = None
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    client = create_client(url, key)
    if token:
        client.postgrest.auth(token)
    try:
        _st().session_state["_sb_client"] = (token, client)
    except Exception:
        pass
    return _readonly.wrap(client)   # D-215: an expired trial writes nothing


# ── Clients ───────────────────────────────────────────────────────────────────

def load_clients(user_id: str) -> list[dict]:
    """Load all clients for the logged-in user."""
    try:
        supabase = get_supabase()
        res = supabase.table("clients") \
            .select("*") \
            .eq("user_id", user_id) \
            .order("company_name") \
            .execute()
        return res.data or []
    except Exception as e:
        _st().error(f"Could not load clients: {e}")
        return []


def create_client_record(user_id: str, profile: dict) -> dict | None:
    """Create a new client profile. Returns the created record.

    S48: also accepts the registry and website fields client_setup.py
    fills in; only those present are written."""
    optional = ("website_url", "enterprise_number", "legal_name",
                "legal_form", "registered_address", "address_street",
                "address_postcode", "address_city", "phone", "vat_number")
    # S59: the company goes into its creator's customer account (a database
    # trigger sets clients.account_id); open the account first if needed.
    ensure_account(user_id)
    try:
        supabase = get_supabase()
        res = supabase.table("clients").insert({
            "user_id": user_id,
            "company_name": profile["company_name"],
            "sector": profile.get("sector", ""),
            "country": profile.get("country", "BE"),
            "company_size": profile.get("company_size", ""),
            "regulations": profile.get("regulations", ["GDPR"]),
            **{f: profile[f] for f in optional if profile.get(f)},
        }).execute()
        created = res.data[0] if res.data else None
        if created:
            log_audit_event(created["id"], "company",
                            f"Created the company {created['company_name']}",
                            user_id=user_id, event_subtype="created")
            backfill_client_alerts(created)   # D-210
        return created
    except Exception as e:
        _st().error(f"Could not create client: {e}")
        return None


def update_client_record(client_id: str, user_id: str, profile: dict) -> bool:
    """Update an existing client profile.

    Filtered on id alone (S38) — not also user_id. RLS now lets a
    workspace member edit the company profile too (has_client_access);
    filtering by the CURRENT session's user_id would silently refuse a
    member's edit even though the database would have allowed it. clients
    itself has a trigger (clients_lock_owner) that prevents user_id from
    ever changing via this UPDATE, so a member editing this cannot use it
    to reassign ownership.
    """
    try:
        supabase = get_supabase()
        supabase.table("clients").update({
            "company_name": profile["company_name"],
            "sector": profile.get("sector", ""),
            "country": profile.get("country", "BE"),
            "company_size": profile.get("company_size", ""),
            "regulations": profile.get("regulations", ["GDPR"]),
        }).eq("id", client_id).execute()
        log_audit_event(client_id, "company", "Updated the company profile",
                        user_id=session_user_id() or user_id, event_subtype="updated",
                        metadata={"fields": ["company_name", "company_size", "country",
                                             "regulations", "sector"]})
        return True
    except Exception as e:
        _st().error(f"Could not update client: {e}")
        return False


# The company-profile fields a user may edit (usability audit batch 2, H9).
# Anything else on clients is written by the page that owns it (NIS2 scope on
# Obligations, wording inserts on Incident wording, breach hours on Incidents).
CLIENT_PROFILE_FIELDS = (
    "company_name", "legal_name", "legal_form", "enterprise_number",
    "registered_address", "country", "sector", "company_size", "regulations",
    "document_languages", "website_url", "contact_email", "dpo_name", "dpo_email",
    # KYC (9 Nov): required at company setup.
    "address_street", "address_postcode", "address_city", "phone", "vat_number",
)


def compose_address(street: str | None, postcode: str | None, city: str | None) -> str | None:
    """registered_address as the documents print it: street, then postcode
    and city, on two lines."""
    town = " ".join(x for x in ((postcode or "").strip(), (city or "").strip()) if x)
    text = "\n".join(x for x in ((street or "").strip(), town) if x)
    return text or None


# D-170: KYC is about the CLIENT company — the account, which signs and pays
# RECOSA. The companies an account monitors have no relation with RECOSA:
# their details are optional and never counted here. The VAT number and the
# company number are optional: not every company has them.
KYC_FIELDS = {"legal_name": "legal name", "country": "country", "address_street": "street",
              "address_postcode": "postcode", "address_city": "city", "phone": "phone number"}


def missing_kyc(account: dict | None) -> list[str]:
    """What a client company (an account) still lacks for KYC."""
    return [label for f, label in KYC_FIELDS.items()
            if not ((account or {}).get(f) or "").strip()]


def update_client_fields(client_id: str, fields: dict) -> bool:
    """Write company-profile fields. Filtered on id alone (S38) — see
    update_client_record's note; RLS decides who may."""
    clean = {k: v for k, v in fields.items() if k in CLIENT_PROFILE_FIELDS}
    try:
        get_supabase().table("clients").update(clean).eq("id", client_id).execute()
        log_audit_event(client_id, "company", "Updated the company profile",
                        user_id=session_user_id(), event_subtype="updated",
                        metadata={"fields": sorted(clean)})
        return True
    except Exception as e:
        _st().error(f"Could not save the company profile: {e}")
        return False


def delete_client_record(client_id: str, user_id: str) -> bool:
    """Delete a client and all their chat history."""
    try:
        supabase = get_supabase()
        supabase.table("clients") \
            .delete() \
            .eq("id", client_id) \
            .eq("user_id", user_id) \
            .execute()
        return True
    except Exception as e:
        _st().error(f"Could not delete client: {e}")
        return False


# ── Chat history ──────────────────────────────────────────────────────────────

def load_chat_history(client_id: str, user_id: str,
                      session_id: str | None = None) -> list[dict]:
    """Load chat history for a client, ordered chronologically.

    If session_id is given, only that conversation is returned.
    Otherwise all messages for the client are returned (legacy behaviour).

    Each returned dict has: role, content, sources (list, possibly empty).

    Filtered on client_id alone (S38) — not also user_id. RLS now grants
    access via has_client_access(client_id), which a workspace member
    satisfies without being the row's own user_id; re-filtering by the
    CURRENT session's user_id here would silently zero out a member's
    view of history someone else on the same client wrote.
    """
    try:
        supabase = get_supabase()
        query = supabase.table("chat_history") \
            .select("id, role, content, sources, session_id, created_at") \
            .eq("client_id", client_id)
        if session_id:
            query = query.eq("session_id", session_id)
        res = query.order("created_at").execute()

        rows = res.data or []
        # Normalise sources to a list so callers never have to null-check.
        for r in rows:
            if not isinstance(r.get("sources"), list):
                r["sources"] = []
        return rows
    except Exception as e:
        _st().error(f"Could not load chat history: {e}")
        return []


def load_chat_sessions(client_id: str, user_id: str) -> list[dict]:
    """Return one summary row per conversation, most recent first.

    Shape: session_id, title, message_count, started_at, last_at.

    Aggregation happens in Python rather than SQL: PostgREST has no GROUP BY,
    and per-client message volumes are small enough that fetching and folding
    is cheaper than maintaining an RPC.

    Filtered on client_id alone (S38) — see load_chat_history's note.
    """
    try:
        supabase = get_supabase()
        res = supabase.table("chat_history") \
            .select("session_id, role, content, created_at") \
            .eq("client_id", client_id) \
            .order("created_at") \
            .execute()

        rows = res.data or []
        sessions: dict[str, dict] = {}

        for r in rows:
            sid = r.get("session_id")
            if not sid:
                continue
            s = sessions.get(sid)
            if s is None:
                s = {
                    "session_id":    sid,
                    "title":         None,
                    "message_count": 0,
                    "started_at":    r.get("created_at"),
                    "last_at":       r.get("created_at"),
                }
                sessions[sid] = s

            s["message_count"] += 1
            s["last_at"] = r.get("created_at")
            # Title = first user message in the conversation.
            if s["title"] is None and r.get("role") == "user":
                content = (r.get("content") or "").strip()
                s["title"] = content or "Untitled conversation"

        result = list(sessions.values())
        for s in result:
            if not s["title"]:
                s["title"] = "Untitled conversation"

        result.sort(key=lambda s: s["last_at"] or "", reverse=True)
        return result
    except Exception as e:
        _st().error(f"Could not load conversations: {e}")
        return []


def save_message(client_id: str, user_id: str, role: str, content: str,
                 session_id: str | None = None,
                 sources: list[dict] | None = None) -> str | None:
    """Save a single message to chat history. Returns the new row id.

    Returns the id (not a bool) so callers can attach per-answer feedback to
    a message that has just been generated, not only to reloaded history.
    The return value is still truthy/falsy-compatible with the old contract.

    session_id is required by the schema (NOT NULL). It defaults to None here
    so that any caller not yet updated fails soft — a fresh uuid is minted
    rather than raising — but callers should always pass the active session.
    """
    try:
        supabase = get_supabase()
        res = supabase.table("chat_history").insert({
            "client_id":  client_id,
            "user_id":    user_id,
            "role":       role,
            "content":    content,
            "session_id": session_id or str(uuid.uuid4()),
            "sources":    sources or [],
        }).execute()
        rows = res.data or []
        return rows[0].get("id") if rows else None
    except Exception as e:
        _st().error(f"Could not save message: {e}")
        return None


def delete_chat_session(client_id: str, user_id: str, session_id: str) -> bool:
    """Delete a single conversation.

    Filtered on client_id alone (S38) — see load_chat_history's note. A
    workspace member can delete a conversation a co-worker started; that is
    the intended shape of shared access, not a gap.
    """
    try:
        supabase = get_supabase()
        supabase.table("chat_history") \
            .delete() \
            .eq("client_id", client_id) \
            .eq("session_id", session_id) \
            .execute()
        return True
    except Exception as e:
        _st().error(f"Could not delete conversation: {e}")
        return False


def clear_chat_history(client_id: str, user_id: str) -> bool:
    """Delete all chat history for a client. Filtered on client_id alone
    (S38) — see load_chat_history's note."""
    try:
        supabase = get_supabase()
        supabase.table("chat_history") \
            .delete() \
            .eq("client_id", client_id) \
            .execute()
        return True
    except Exception as e:
        _st().error(f"Could not clear chat history: {e}")
        return False


# ── Client profile → system prompt ───────────────────────────────────────────

def build_client_context(client: dict) -> str:
    """Convert a client profile into a context string for the system prompt."""
    if not client:
        return ""

    regulations = client.get("regulations") or ["GDPR"]
    if isinstance(regulations, list):
        reg_str = ", ".join(regulations)
    else:
        reg_str = str(regulations)

    size_map = {
        "1-10": "1 to 10 employees",
        "11-50": "11 to 50 employees",
        "51-150": "51 to 150 employees",
        "150+": "more than 150 employees",
    }
    size_str = size_map.get(client.get("company_size", ""), client.get("company_size", "unknown size"))

    country_map = {"BE": "Belgium", "FR": "France", "EU": "EU (no specific country)"}
    country_str = country_map.get(client.get("country", "BE"), client.get("country", "Belgium"))

    return (
        f"CLIENT PROFILE:\n"
        f"- Company: {client.get('company_name', 'Unknown')}\n"
        f"- Sector: {client.get('sector', 'Not specified')}\n"
        f"- Country: {country_str}\n"
        f"- Size: {size_str}\n"
        f"- Applicable regulations: {reg_str}\n"
    )


# ── Supabase Storage ──────────────────────────────────────────────────────────

_ADMIN_CLIENT = None


def get_supabase_admin() -> Client:
    """Get Supabase client with service role for storage operations."""
    # Reused across calls for the same reason as get_supabase(); the service
    # key carries no per-user state, so one per process is enough.
    global _ADMIN_CLIENT
    if _ADMIN_CLIENT is None:
        url = os.environ.get("SUPABASE_URL")
        key = os.environ.get("SUPABASE_SERVICE_KEY") or os.environ.get("SUPABASE_KEY")
        _ADMIN_CLIENT = create_client(url, key)
    return _readonly.wrap(_ADMIN_CLIENT)   # D-215: unchanged outside a read-only session


def upload_file(bucket: str, path: str, file_bytes: bytes,
                content_type: str = "application/octet-stream") -> str | None:
    """Upload file to Supabase Storage. Returns storage path on success.

    S44: error path uses print(), not _st() — this is called from
    monitor_audits.py (a GitHub Actions cron script with no Streamlit
    installed), where _st()'s lazy `import streamlit` would itself raise
    ModuleNotFoundError inside the except block. Same reasoning as
    start_monitor_run's own print()-only error handling.
    """
    try:
        supabase = get_supabase_admin()
        supabase.storage.from_(bucket).upload(
            path=path,
            file=file_bytes,
            file_options={"content-type": content_type, "upsert": "true"},
        )
        return path
    except Exception as e:
        print(f"Could not upload file to storage: {e}")
        return None


def delete_file(bucket: str, path: str) -> bool:
    """Remove one object from Supabase Storage.

    Service role, like upload_file: storage policies are written for uploads
    from the app, and a delete that silently no-ops leaves the file behind
    while the caller believes it is gone.
    """
    try:
        get_supabase_admin().storage.from_(bucket).remove([path])
        return True
    except Exception as e:
        print(f"Could not delete {bucket}/{path}: {e}")
        return False


def get_signed_url(bucket: str, path: str, expires_in: int = 3600) -> str | None:
    """Get a temporary signed URL for a private file."""
    try:
        supabase = get_supabase_admin()
        res = supabase.storage.from_(bucket).create_signed_url(path, expires_in)
        return res.get("signedURL") or res.get("signed_url")
    except Exception as e:
        _st().warning(f"Could not get signed URL: {e}")
        return None


def update_document_paths(doc_id: str, user_id: str,
                           file_path_docx: str | None,
                           file_path_pdf: str | None,
                           file_path_odt: str | None = None,
                           file_path_xlsx: str | None = None) -> bool:
    """Save storage paths back to documents table.

    S26 adds xlsx. One documents row can carry several representations of the
    SAME record (D-29) — never one row per format, or S27 tracks two adoption
    states for one document.

    Keyword-safe: xlsx is last and optional, so existing positional callers are
    unaffected.
    """
    try:
        supabase = get_supabase()
        update = {}
        if file_path_docx:
            update["file_path_docx"] = file_path_docx
        if file_path_pdf:
            update["file_path_pdf"] = file_path_pdf
        if file_path_odt:
            update["file_path_odt"] = file_path_odt
        if file_path_xlsx:
            update["file_path_xlsx"] = file_path_xlsx
        if not update:
            return False
        supabase.table("documents") \
            .update(update) \
            .eq("id", doc_id) \
            .execute()
        return True
    except Exception as e:
        _st().warning(f"Could not update document paths: {e}")
        return False


def update_audit_path(audit_id: str, file_path_pdf: str) -> bool:
    """Save storage path back to audits table.

    S44: error path uses print(), not _st() — see upload_file's note,
    same reasoning (called from monitor_audits.py, a Streamlit-free
    cron script).
    """
    try:
        supabase = get_supabase_admin()
        supabase.table("audits") \
            .update({"file_path_pdf": file_path_pdf}) \
            .eq("id", audit_id) \
            .execute()
        return True
    except Exception as e:
        print(f"Could not update audit path: {e}")
        return False


# ── Web audit: domain verification, rate limiting, save (S41, S43, S44) ────
# Moved here from pages/audit.py (S44): monitor_audits.py, a GitHub Actions
# cron script with no Streamlit installed, needs domains_match() and
# save_audit() to gate and record scheduled re-runs the same way the two
# live Streamlit flows do — and cannot import pages/audit.py at all, since
# that module runs UI code at import time. pages/audit.py now imports
# these from here instead of defining them locally; behaviour for the two
# existing flows is unchanged except save_audit's failure path (see its
# own docstring below).

AUDIT_IP_LIMIT = int(os.environ.get("AUDIT_IP_LIMIT") or "3")   # empty counts as unset (D-172)
AUDIT_IP_WINDOW_HOURS = int(os.environ.get("AUDIT_IP_WINDOW_HOURS") or "24")


def domains_match(email_domain: str, site_domain: str) -> bool:
    """S43. True if the requester's email domain is the site's own domain,
    or the two are subdomain-related in either direction (bob@acme.com may
    audit acme.com or app.acme.com; bob@mail.acme.com may audit acme.com).

    This is the actual domain-verification control: a free audit is for
    auditing a site you have an email address at, not any site on the
    internet. No DNS/TXT-record challenge — an email domain match is a
    weaker proof of ownership than that, but it is real (you cannot type
    someone else's professional domain into your own inbox), costs nothing
    to check, and matches the bar every other input on this form already
    clears at (is_free_email, not a verified account).
    """
    email_domain = (email_domain or "").lower()
    site_domain = (site_domain or "").lower()
    if not email_domain or not site_domain:
        return False
    return (
        site_domain == email_domain
        or site_domain.endswith("." + email_domain)
        or email_domain.endswith("." + site_domain)
    )


def check_site_domain_used(site_domain: str) -> bool:
    """True if this exact site has already had a free anonymous audit.

    S43: keyed on the SITE's domain, not the requester's email domain.
    Before this, the block was keyed on the email's domain — which meant
    two different people at two different companies could each request a
    free audit of the same THIRD site, repeatedly, since nothing tied the
    reuse check to what was actually being audited. Once domains_match()
    enforces that the requester's email is at the site's own domain,
    checking by site_domain is both the correct anti-abuse key and a real
    limit on reruns of one's own site (once, ever, same as before this
    fix — the mechanism is unchanged, only what it's keyed on).
    """
    try:
        supabase = get_supabase_admin()
        res = supabase.table("audits") \
            .select("id") \
            .eq("site_domain", site_domain) \
            .is_("user_id", "null") \
            .execute()
        return len(res.data) > 0
    except Exception:
        return False


def check_ip_rate_limited(ip_address: str | None) -> bool:
    """True if this IP has already used up its anonymous-audit allowance
    for the current window.

    None/unknown IP fails OPEN — this check is additive to
    check_site_domain_used, not a replacement for it, so an IP this app
    could not determine should not block someone the domain check would
    otherwise have let through.
    """
    if not ip_address:
        return False
    try:
        since = (
            datetime.now(timezone.utc) - timedelta(hours=AUDIT_IP_WINDOW_HOURS)
        ).isoformat()
        res = (
            get_supabase_admin().table("audits")
            .select("id", count="exact")
            .eq("ip_address", ip_address)
            .is_("user_id", "null")
            .gte("created_at", since)
            .execute()
        )
        return (res.count or 0) >= AUDIT_IP_LIMIT
    except Exception:
        return False


def save_audit(email, email_domain, website_url, audit_result, user_id=None,
                client_id=None, ip_address=None, site_domain=None):
    """Insert one audits row. Returns the new row id, or None on failure.

    S44: error path uses print(), not the st.warning() this had when it
    lived in pages/audit.py — monitor_audits.py calls this too, and has
    no Streamlit installed. The two existing Streamlit call sites already
    tolerate a None return without depending on the toast (chat.py-style
    "check the return value" pattern, not "the warning was the signal").
    """
    try:
        supabase = get_supabase_admin()
        record = {
            "email": email,
            "email_domain": email_domain,
            "website_url": website_url,
            "risk_level": audit_result.risk_level,
            "report_data": {
                "score": audit_result.score,
                "ok_count": audit_result.ok_count,
                "warn_count": audit_result.warn_count,
                "fail_count": audit_result.fail_count,
            }
        }
        if user_id:
            record["user_id"] = user_id
        if client_id:
            record["client_id"] = client_id
        if ip_address:
            record["ip_address"] = ip_address
        if site_domain:
            record["site_domain"] = site_domain
        res = supabase.table("audits").insert(record).execute()
        return res.data[0]["id"] if res.data else None
    except Exception as e:
        print(f"Could not save audit record: {e}")
        return None


# ── Audit subscriptions (S44) ───────────────────────────────────────────

def create_audit_subscription(
    user_id: str, client_id: str | None, website_url: str,
    site_domain: str, email: str, frequency_days: int,
) -> bool:
    """Subscribe a verified domain to recurring audits. Upsert on
    (user_id, site_domain) — resubscribing just updates the frequency."""
    try:
        get_supabase().table("audit_subscriptions").upsert({
            "user_id": user_id,
            "client_id": client_id,
            "website_url": website_url,
            "site_domain": site_domain,
            "email": email,
            "frequency_days": frequency_days,
            "active": True,
        }, on_conflict="user_id,site_domain").execute()
        return True
    except Exception as e:
        print(f"Could not create audit subscription: {e}")
        return False


def list_audit_subscriptions(user_id: str) -> list[dict]:
    """This account's active recurring-audit subscriptions."""
    try:
        res = (get_supabase().table("audit_subscriptions")
               .select("*").eq("user_id", user_id).eq("active", True)
               .order("created_at").execute())
        return res.data or []
    except Exception:
        return []


def deactivate_audit_subscription(subscription_id: str, user_id: str) -> bool:
    """Unsubscribe. Filtered on id alone, trusting RLS (auth.uid() =
    user_id) the same way every S38-era write does — user_id kept as a
    parameter so the call site reads as an ownership-scoped action even
    though the database is what actually enforces it."""
    try:
        get_supabase().table("audit_subscriptions") \
            .update({"active": False}).eq("id", subscription_id).execute()
        return True
    except Exception as e:
        print(f"Could not deactivate audit subscription {subscription_id}: {e}")
        return False


def load_document_files(user_id: str, client_id: str | None) -> list[dict]:
    """Load document records with file paths for history display.

    Filtered on client_id when given, not also user_id (S38) — RLS now
    grants access via has_client_access(client_id, user_id), which falls
    back to plain ownership only when client_id is NULL (the external-
    company path). Re-filtering by the current session's user_id here
    would zero out a workspace member's view of a co-worker's documents.
    """
    try:
        supabase = get_supabase()
        q = supabase.table("documents") \
            .select("id, document_type, language, company_name, generated_at, "
                    "file_path_docx, file_path_pdf, file_path_odt, "
                    "file_path_xlsx, outstanding_fields, document_group_id") \
            .order("generated_at", desc=True) \
            .limit(20)
        if client_id:
            q = q.eq("client_id", client_id)
        else:
            q = q.eq("user_id", user_id)
        return q.execute().data or []
    except Exception as e:
        _st().warning(f"Could not load document history: {e}")
        return []


def load_audit_files(email_domain: str | None = None,
                     user_id: str | None = None) -> list[dict]:
    """Load audit records with file paths."""
    try:
        supabase = get_supabase_admin()
        q = supabase.table("audits") \
            .select("id, website_url, risk_level, created_at, file_path_pdf, email") \
            .order("created_at", desc=True) \
            .limit(10)
        if email_domain:
            q = q.eq("email_domain", email_domain)
        if user_id:
            q = q.eq("user_id", user_id)
        return q.execute().data or []
    except Exception:
        return []


# ── Client document repository ────────────────────────────────

def get_current_client_documents(
    client_id: str, user_id: str, language: str | None = None,
) -> dict:
    """In-force document per doc_type for a client. Shape unchanged.

    S27 added language to the register key, so a doc_type can now have several
    in-force rows — one per language. This still returns one per doc_type,
    because gap scoring and the dashboard both assume that shape and changing
    it is a separate migration.

    Which one: the requested language if present, else whichever came back
    first. A gap assessment scores the CONTENT of a policy, and the French and
    English versions of the same adopted policy say the same thing — so for
    scoring purposes the choice is not material. For the per-language dashboard
    rollup, use get_register_status() instead, which returns all of them.
    """
    try:
        rows = (get_supabase().table("client_documents").select("*")
                .eq("client_id", client_id)
                .eq("status", "in_force").execute().data or [])
        out: dict = {}
        for r in rows:
            dt = r["document_type"]
            if dt not in out or (language and r.get("language") == language):
                out[dt] = r
        return out
    except Exception:
        return {}


def get_register_status(client_id: str, user_id: str) -> dict:
    """Every register row grouped as {doc_type: {language: row}}.

    The per-language view the dashboard rollup needs: "Privacy Policy — in
    force (FR), outdated (EN), not available (NL)". Includes drafts, so a
    generated-but-not-adopted document shows as present-and-not-adopted rather
    than missing — the distinction that stops the S27 adoption step reading as
    a score regression.
    """
    try:
        rows = (get_supabase().table("client_documents").select("*")
                .eq("client_id", client_id)
                .in_("status", ["draft", "in_force"])
                .order("uploaded_at", desc=True).execute().data or [])
        out: dict = {}
        for r in rows:
            per_lang = out.setdefault(r["document_type"], {})
            existing = per_lang.get(r["language"])
            # in_force beats draft; otherwise the most recent draft wins.
            if existing is None or (
                existing["status"] == "draft" and r["status"] == "in_force"
            ):
                per_lang[r["language"]] = r
        return out
    except Exception:
        return {}


def get_document_versions(client_id: str, sb=None) -> list[dict]:
    """S67 (D-188). Every version of every document, any status, for heartbeat.py.

    Unlike get_register_status this keeps superseded versions: they carry the
    retention dates and most legal holds. `sb` lets the nightly job pass its
    service-role client; the app reads as the signed-in user.
    """
    try:
        return ((sb or get_supabase()).table("client_documents")
                .select("id, document_type, language, version, status, adopted_at, "
                        "effective_from, retain_until, legal_hold, hold_set_on")
                .eq("client_id", client_id).execute().data or [])
    except Exception as e:
        print(f"Document versions not read: {e}")
        return []


def get_website_drift(client_id: str, sb=None) -> dict | None:
    """D-218. What the nightly crawl last saw on the company's website.

    Raises rather than returning None on a read error: None means "nothing to
    check", and the action plan would close every drift finding on it.
    """
    rows = ((sb or get_supabase()).table("clients").select("website_drift")
            .eq("id", client_id).execute().data or [])
    return (rows[0].get("website_drift") if rows else None)


def set_published_url(document_row_id: str, url: str | None) -> bool:
    """D-218. Where a policy version is published, for the website-drift crawl."""
    try:
        get_supabase().table("client_documents").update(
            {"published_url": (url or "").strip() or None}
        ).eq("id", document_row_id).execute()
        return True
    except Exception as e:
        print(f"Published address not saved: {e}")
        return False


def get_client_document_history(
    client_id: str, user_id: str, document_type: str,
    language: str | None = None,
) -> list[dict]:
    """Full history for a doc_type, newest first.

    Ordered by uploaded_at, not version: drafts carry no version number (S27),
    and ordering by a NULL column drops them or scatters them depending on the
    backend. The history view is also where a client sees their drafts.
    """
    try:
        q = (get_supabase().table("client_documents").select("*")
             .eq("client_id", client_id)
             .eq("document_type", document_type))
        if language:
            q = q.eq("language", language)
        return q.order("uploaded_at", desc=True).execute().data or []
    except Exception:
        return []


# Document source values written to client_documents.source.
#
# APPEND-ONLY, same rule as the reference vocabularies: client rows hold these
# as plain text, so a renamed value orphans every row that carries it.
# "complai_generated" was written by every generation before S26 and is
# deliberately NOT backfilled — it is the honest record of what produced those
# documents.
DOCUMENT_SOURCES = {
    "recosa_generated": "Generated by RECOSA",
    "complai_generated": "Generated by RECOSA",
    "client_upload": "Uploaded by the client",
    "client_modified": "Generated by RECOSA, then modified by the client",
    "client_supplied": "Supplied by the client",
}


def document_source_label(source: str | None) -> str:
    """Readable label for a source value, live or historical."""
    if not source:
        return "Unknown"
    return DOCUMENT_SOURCES.get(source, source)


def _doc_label(doc_type: str) -> str:
    """Readable name for a doc_type, falling back to the code.

    Audit summaries are read by clients and shown to auditors, and "dpa v2"
    is an internal identifier. Imported lazily: database.py is imported by
    obligations-adjacent modules and a module-level import risks a cycle for
    what is a display concern.
    """
    try:
        from obligations import DOCUMENT_TYPES  # noqa: PLC0415
        return DOCUMENT_TYPES.get(doc_type, doc_type)
    except Exception:
        return doc_type


# ── S27: register statuses ────────────────────────────────────────────────
#
# APPEND-ONLY, same rule as DOCUMENT_SOURCES above.
#
# 'withdrawn' was considered and rejected: an abandoned draft is deleted, and a
# status that only ever applies to documents nobody used adds a state to every
# query for no benefit.
DOCUMENT_STATUSES = {
    "draft":      "Draft — not yet adopted",
    "in_force":   "In force",
    "superseded": "Superseded",
    "archived":   "Archived — no longer applicable",
}

# Retention of superseded versions, in years after they cease to apply.
#
# NOT A STATUTORY PERIOD. There is no GDPR rule stating how long a superseded
# transparency notice must be kept; the requirement is Art. 5(2) accountability
# — the client must be able to demonstrate what information it provided at the
# time the processing took place. Five years is a risk-management working
# figure, shown to the client with its reasoning rather than asserted as law
# (D-50, D-51), and configurable per deployment.
#
# VERIFIED 18 Sept 2026 against the primary sources, not a secondary summary.
# The Belgian DPA's own "Check-list cookies" (autoriteprotectiondonnees.be/
# publications/checklist-cookies.pdf), under "Responsabilité", confirms the
# WHAT: "je conserve les versions précédentes de ma politique en matière de
# cookies, j'indique une date et un numéro de version" — retain previous
# versions, dated and version-numbered. That part of this file's practice is
# correctly aligned with actual guidance.
#
# It does NOT confirm the FIVE YEARS. The Belgian DPA's own checklist states
# no duration for this and points readers to CNIL's recommendation (point 48,
# "S'agissant de la preuve de validité du consentement") for more detail —
# read directly, point 48 lists four non-exclusive ways to EVIDENCE consent
# (escrowed/hashed code versions, timestamped screenshots per site version,
# third-party audits, CMP configuration records) and specifies no retention
# period for any of them either. The only durations either document states
# anywhere are unrelated: 6 months for consent-choice cookies, 13/25 months
# for exempted audience-measurement trackers. No "5 years" figure exists in
# either source. The comment above already said this honestly — "a
# risk-management working figure... not asserted as law" — that framing was
# correct and stays correct; this just closes the "confirm against the
# primary source" item, rather than changing the figure or its status.
SUPERSEDED_RETENTION_YEARS = int(
    os.environ.get("SUPERSEDED_RETENTION_YEARS", "5")
)


def register_client_document(
    user_id: str,
    client_id: str,
    document_type: str,
    file_path: str,
    source: str = "client_upload",
    change_comment: str = "",
    language: str = "en",
    document_id: str | None = None,
    template_version_id: str | None = None,
    source_revision: int | None = None,
) -> str | None:
    """Record a document as a DRAFT. Returns the new row id, or None.

    S27: this no longer adopts. Generating a document is not the same event as
    beginning to operate under it — a DPA nobody has signed is not in force,
    and the register asserting otherwise from the moment of generation was
    simply false.

    It also no longer assigns a version. Version numbers are public facts that
    appear on the document, and three discarded drafts consuming v4, v5 and v6
    leave a published sequence reading v3 -> v7 with no explanation for the
    gap. Numbering happens in adopt_client_document().

    Callers that want the old behaviour — generate and immediately operate
    under it — call adopt_client_document() straight after. That is a decision
    they now have to make explicitly, which is the point.
    """
    try:
        res = get_supabase().table("client_documents").insert({
            "user_id": user_id,
            "client_id": client_id,
            "document_type": document_type,
            "language": language,
            "status": "draft",
            "version": None,
            "file_path": file_path,
            "source": source,
            "change_comment": change_comment,
            "document_id": document_id,
            "template_version_id": template_version_id,
            "source_revision": source_revision,
        }).execute()
        return (res.data or [{}])[0].get("id")
    except Exception as e:
        print(f"Could not register document draft: {e}")
        return None


def adopt_client_document(
    document_row_id: str,
    user_id: str,
    effective_from: "date | None" = None,
    published_at: "date | None" = None,
    change_comment: str | None = None,
    published_url: str | None = None,
) -> dict | None:
    """Move a draft to in_force, superseding whatever it replaces.

    Explicit supersede-then-insert, NEVER an upsert: the one-in-force rule is a
    partial unique index, and partial indexes cannot serve as ON CONFLICT
    arbiters (42P10).

    Order matters. The predecessor is superseded FIRST, because the index
    rejects two in_force rows for the same key — doing it the other way round
    fails on every adoption after the first.

    Not atomic. PostgREST has no transaction across calls, so a failure between
    the two writes leaves a key with no in_force document: visible, wrong, and
    fixable by re-adopting. The alternative is a Postgres function, which is
    the right answer if this ever runs concurrently for one client — noted
    rather than built, because today it does not.
    """
    from datetime import date as _date
    try:
        supabase = get_supabase()

        row = (supabase.table("client_documents").select("*")
               .eq("id", document_row_id)
               .execute().data or [None])[0]
        if not row:
            return None
        if row["status"] != "draft":
            # Already adopted, or superseded. Not an error worth raising — the
            # client pressed a button twice — but not a second adoption either.
            return row

        effective = effective_from or _date.today()

        # The predecessor, if any.
        prev = (supabase.table("client_documents").select("id, version")
                .eq("client_id", row["client_id"])
                .eq("document_type", row["document_type"])
                .eq("language", row["language"])
                .eq("status", "in_force")
                .execute().data or [None])[0]

        if prev:
            # superseded_on equals the successor's effective_from rather than
            # being set independently: two dates set by hand produce gaps or
            # overlaps in the timeline, and both are wrong when an auditor asks
            # what applied in March.
            retain_until = _date(
                effective.year + SUPERSEDED_RETENTION_YEARS,
                effective.month, effective.day,
            )
            supabase.table("client_documents").update({
                "status": "superseded",
                "superseded_on": effective.isoformat(),
                "superseded_by": document_row_id,
                "retain_until": retain_until.isoformat(),
            }).eq("id", prev["id"]).execute()

        # Dense sequence: the highest version ever issued for this key, not the
        # count of rows, so a deleted draft cannot renumber anything.
        highest = (supabase.table("client_documents").select("version")
                   .eq("client_id", row["client_id"])
                   .eq("document_type", row["document_type"])
                   .eq("language", row["language"])
                   .not_.is_("version", "null")
                   .order("version", desc=True).limit(1)
                   .execute().data or [{}])
        next_version = (highest[0].get("version") or 0) + 1 if highest else 1

        patch = {
            "status": "in_force",
            "version": next_version,
            "adopted_at": datetime.now(timezone.utc).isoformat(),
            "effective_from": effective.isoformat(),
        }
        if published_at:
            patch["published_at"] = published_at.isoformat()
        if change_comment is not None:
            patch["change_comment"] = change_comment
        if (published_url or "").strip():
            # D-218: where it is published, for the website-drift crawl.
            patch["published_url"] = published_url.strip()

        updated = (supabase.table("client_documents").update(patch)
                   .eq("id", document_row_id).execute().data or [None])[0]

        log_audit_event(
            company_id=row["client_id"],
            user_id=user_id,
            event_type="document",
            event_subtype="adopted",
            resource_id=document_row_id,
            summary=(
                f"{_doc_label(row['document_type'])} v{next_version} "
                f"({row['language'].upper()}) in force from "
                f"{effective.isoformat()}"
            ),
            metadata={
                "document_type": row["document_type"],
                "language": row["language"],
                "version": next_version,
                "source": row.get("source"),
                "source_revision": row.get("source_revision"),
                "supersedes_version": (prev or {}).get("version"),
            },
        )
        return updated
    except Exception as e:
        print(f"Could not adopt document: {e}")
        return None


def archive_client_document(
    document_row_id: str, user_id: str, reason: str = "",
) -> bool:
    """Retire an in-force document that nothing replaces.

    Distinct from supersession. A client who stops processing on another
    controller's behalf retires their DPA: nothing takes its place, the
    obligation simply ended. Without this the only way to express it is a
    supersession chain pointing at nothing.
    """
    from datetime import date as _date
    try:
        supabase = get_supabase()
        row = (supabase.table("client_documents").select("*")
               .eq("id", document_row_id)
               .execute().data or [None])[0]
        if not row or row["status"] != "in_force":
            return False
        today = _date.today()
        supabase.table("client_documents").update({
            "status": "archived",
            "superseded_on": today.isoformat(),
            "retain_until": _date(
                today.year + SUPERSEDED_RETENTION_YEARS, today.month, today.day
            ).isoformat(),
            "change_comment": reason or row.get("change_comment") or "",
        }).eq("id", document_row_id).execute()

        log_audit_event(
            company_id=row["client_id"], user_id=user_id,
            event_type="document", event_subtype="archived",
            resource_id=document_row_id,
            summary=(f"{_doc_label(row['document_type'])} v{row.get('version')} "
                     f"({row['language'].upper()}) archived"),
            metadata={"reason": reason},
        )
        return True
    except Exception as e:
        print(f"Could not archive document: {e}")
        return False


def get_template_languages() -> dict[str, set]:
    """{doc_type: {languages}} for which an in-force template exists.

    Lets the product tell its own gap apart from the client's. "Not available
    in NL" and "you have not adopted the NL version" look identical on a
    dashboard and are opposite findings: one is RECOSA's work, the other is
    the client's. Showing the second when the first is true blames a client
    for a template that was never written.

    documents.py currently infers this by subtracting generated languages from
    the client's list, which is a guess. This is the fact.
    """
    try:
        rows = (get_supabase().table("document_template_versions")
                .select("language, status, document_templates(doc_type)")
                .eq("status", "in_force").execute().data or [])
        out: dict[str, set] = {}
        for r in rows:
            dt = ((r.get("document_templates") or {}) or {}).get("doc_type")
            if dt and r.get("language"):
                out.setdefault(dt, set()).add(r["language"].lower())
        return out
    except Exception as e:
        print(f"Could not read template languages: {e}")
        return {}


def get_latest_draft(
    client_id: str, user_id: str, document_type: str, language: str,
) -> dict | None:
    """The most recent unadopted draft for one key, or None.

    Generation writes a draft and returns nothing to the page, so the adoption
    control has to find it. Newest first: a client who regenerates twice before
    adopting means the second one.
    """
    try:
        rows = (get_supabase().table("client_documents").select("*")
                .eq("client_id", client_id)
                .eq("document_type", document_type)
                .eq("language", language).eq("status", "draft")
                .order("uploaded_at", desc=True).limit(1)
                .execute().data or [])
        return rows[0] if rows else None
    except Exception:
        return None


def delete_draft_document(document_row_id: str, user_id: str) -> bool:
    """Delete an unadopted draft and its file. Refuses anything else.

    A draft carries no version and nothing points at it, so removing one
    leaves no gap in the published sequence and breaks no supersession chain.
    That is the whole reason version numbers are assigned at adoption rather
    than at generation.

    THE STATUS GUARD IS HERE, NOT IN THE UI. An in_force or superseded row is
    the accountability record — the answer to "what were we operating under in
    March" — and the retention and legal-hold work in this sprint exists
    precisely to stop those disappearing. pages/gap.py already writes to this
    table outside the store layer, so a check that lives only in a page is a
    check that can be walked around.

    The storage object goes too. Deleting the row alone would orphan the file:
    invisible in the product, still stored, and still the client's personal
    data. The `documents` generation-log row is deliberately KEPT — that a
    generation happened is true regardless of whether its output was kept.
    """
    try:
        supabase = get_supabase()
        row = (supabase.table("client_documents").select("*")
               .eq("id", document_row_id)
               .execute().data or [None])[0]
        if not row:
            return False
        if row.get("status") != "draft":
            print(
                f"Refusing to delete {document_row_id}: status is "
                f"{row.get('status')!r}, not draft."
            )
            return False

        # EVERY format, not just the DOCX.
        #
        # client_documents.file_path is the docx. A generation writes up to
        # four objects — docx, pdf, odt, xlsx — and deleting one left three
        # behind: invisible in the product, still in storage, still the
        # client's personal data. That is the failure this delete exists to
        # prevent, one layer out from where it was being prevented.
        paths = {row.get("file_path")}
        if row.get("document_id"):
            gen = (supabase.table("documents")
                   .select("file_path_docx, file_path_pdf, file_path_odt, "
                           "file_path_xlsx")
                   .eq("id", row["document_id"]).execute().data or [{}])[0]
            paths |= {v for v in gen.values() if v}
        for _p in {x for x in paths if x}:
            delete_file("compliance-files", _p)

        supabase.table("client_documents").delete() \
            .eq("id", document_row_id).execute()

        # The generation row SURVIVES — that a generation happened is true
        # whether or not its output was kept — but it is marked, so the history
        # can say "file discarded" instead of offering download links to
        # objects that are gone. Without this the page renders buttons and a
        # 404, which reads as a storage failure rather than as the client's own
        # deliberate act.
        if row.get("document_id"):
            supabase.table("documents").update({
                "file_path_docx": None, "file_path_pdf": None,
                "file_path_odt": None, "file_path_xlsx": None,
                "files_discarded_at": datetime.now(timezone.utc).isoformat(),
            }).eq("id", row["document_id"]).execute()

        # A discarded draft is still something that happened, and the event
        # costs nothing. It is also the only remaining trace once the row and
        # the file are gone.
        log_audit_event(
            company_id=row["client_id"],
            user_id=user_id,
            event_type="document",
            event_subtype="draft_deleted",
            resource_id=document_row_id,
            summary=(
                f"{_doc_label(row['document_type'])} draft "
                f"({row['language'].upper()}) deleted before adoption"
            ),
            metadata={
                "document_type": row["document_type"],
                "language": row["language"],
                "source": row.get("source"),
            },
        )
        return True
    except Exception as e:
        print(f"Could not delete draft: {e}")
        return False


def set_document_comment(
    document_row_id: str, user_id: str, comment: str,
) -> bool:
    """Set the change note on one register row.

    Keyed on the row id. pages/gap.py previously updated this by matching
    file_path, which is not a stable key: re-uploading to the same path would
    rewrite the note on the superseded version as well as the current one.
    """
    try:
        get_supabase().table("client_documents") \
            .update({"change_comment": comment}) \
            .eq("id", document_row_id).execute()
        return True
    except Exception as e:
        print(f"Could not save change comment: {e}")
        return False


def set_legal_hold(
    document_row_id: str, user_id: str, on: bool, reason: str = "",
) -> bool:
    """Suspend deletion for a document relevant to a live matter.

    Without this, a retention rule deletes the evidence during the proceeding
    that needs it.

    hold_set_on is stamped on set and CLEARED on release, so a hold set again
    later ages from its own start rather than from the first one ever placed.
    S57 reads it to ask, thirty days on, whether the hold is still necessary —
    a hold that outlives its proceeding means retaining personal data past the
    client's own retention period, which is an Art. 5(1)(e) problem rather than
    an untidy one.
    """
    from datetime import datetime as _dt, timezone as _tz
    try:
        supabase = get_supabase()

        # Read first: the audit event needs what the row looked like BEFORE the
        # change, and hold_set_on is cleared on release — so the duration it
        # was held for exists only in this moment. Without capturing it here, a
        # document that spent two years under hold becomes indistinguishable
        # from one that never was.
        row = (supabase.table("client_documents")
               .select("client_id, document_type, language, version, "
                       "hold_set_on, hold_reason")
               .eq("id", document_row_id)
               .execute().data or [None])[0]
        if not row:
            return False

        supabase.table("client_documents").update({
            "legal_hold": on,
            "hold_reason": reason if on else None,
            "hold_set_on": _dt.now(_tz).isoformat() if on else None,
        }).eq("id", document_row_id).execute()

        # A hold is a statement about live litigation or an investigation, and
        # RELEASING one is what allows the document to be deleted. If that
        # decision is ever questioned, the absence of a record is the problem:
        # nobody can show who decided, when, or on what basis.
        #
        # Adoption, archiving and draft deletion already write events. This was
        # the gap, and it is the one where the trail matters most.
        held_days = None
        if not on and row.get("hold_set_on"):
            try:
                started = _dt.fromisoformat(
                    str(row["hold_set_on"]).replace("Z", "+00:00"))
                held_days = (_dt.now(started.tzinfo) - started).days
            except (ValueError, TypeError):
                held_days = None

        _label = (
            f"{_doc_label(row['document_type'])} v{row.get('version') or '—'} "
            f"({(row.get('language') or '').upper()})"
        )
        # "after 0 day(s)" is true and reads like a bug.
        _duration = (
            "" if held_days is None
            else " the same day" if held_days == 0
            else f" after {held_days} day(s)"
        )
        log_audit_event(
            company_id=row["client_id"],
            user_id=user_id,
            event_type="document",
            event_subtype="hold_set" if on else "hold_released",
            resource_id=document_row_id,
            summary=(
                f"Legal hold placed on {_label}" if on else
                f"Legal hold released on {_label}{_duration}"
            ),
            metadata={
                "document_type": row["document_type"],
                "language": row.get("language"),
                "version": row.get("version"),
                # Optional on both sides — friction on a control used during a
                # live matter is friction at the worst possible moment — but
                # recorded whenever given, and the reason the hold was
                # originally placed is carried into the release event so the
                # two are readable together.
                "reason": reason or None,
                "hold_reason_at_release": row.get("hold_reason") if not on else None,
                "held_days": held_days,
                "hold_set_on": row.get("hold_set_on"),
            },
        )
        return True
    except Exception as e:
        print(f"Could not set legal hold: {e}")
        return False


# ── Profiles & roles ──────────────────────────────────────────

def create_user_profile(
    user_id: str, email: str, subscription_tier: str = "professional",
    signup_source: str | None = None, pending_result: dict | None = None,
) -> bool:
    """S37, corrected after S38: NOT the only writer of a profiles row.

    A database trigger, on_auth_user_created -> handle_new_user(), already
    inserts (id, email, role='client') on every auth.users signup — found
    via the Supabase MCP server's execute_sql during S38, invisible to a
    repo grep since it lives in the database, not in this codebase. It
    never sets subscription_tier, which is what this function actually
    contributes: the plan choice made at signup. Upsert rather than
    insert, so this works whether the trigger already created the row or
    not, and is idempotent either way. Every read already tolerates a
    missing row regardless (get_user_profile() returns {} on error) — but
    before this function existed, no tier was ever recorded for a real
    signup.

    Upsert, not insert: a retried signup click can't fail on a duplicate
    key. Only the three columns here are touched on conflict — full_name,
    ui_language and role are left alone, so this is safe to call again
    without clobbering anything a later profile edit set.
    """
    try:
        row = {
            "id": user_id,
            "email": email,
            "subscription_tier": subscription_tier,
        }
        # S49: where the signup came from, and the free check result it
        # brought with it (shown on its first login, after confirmation).
        if signup_source:
            row["signup_source"] = signup_source
        if pending_result:
            row["pending_result"] = pending_result
        get_supabase_admin().table("profiles").upsert(row, on_conflict="id").execute()
    except Exception as e:
        print(f"Could not create profile: {e}")
        return False
    # S59: a self sign-up opens its customer account at once, with the plan
    # chosen; an invited person joins someone else's and opens none.
    if signup_source != "invite":
        ensure_account(user_id, plan=subscription_tier)
    return True


# ── Subscription status (S49, D-115) ─────────────────────────────────────
# registered → trial → active, or trial → expired. A registered or expired
# account sees its free check result and the subscribe page, nothing else.
# Until Stripe (S46), "active" is set by an admin by hand.

TRIAL_DAYS = 14

SUBSCRIPTION_STATUSES = {
    "registered": "Trial not started",   # D-211: no free accounts; starts at login
    "trial":      "Trial",
    "active":     "Subscribed",
    "expired":    "Trial ended",
}


# ── Customer accounts (S59, D-151) ───────────────────────────────────────
# The plan, status and trial belong to the customer account — the
# contracting party — not to a person. Its companies point to it
# (clients.account_id, set by a trigger on insert). Every change closes the
# open period in account_periods and opens the next: the history is
# append-only (a database trigger refuses anything else). Written with the
# service role only.

ACCOUNT_STATUSES = {**SUBSCRIPTION_STATUSES, "cancelled": "Cancelled", "blocked": "Blocked"}   # D-217
# Plans that hold more than one company (Advisory: a consultant's clients;
# Enterprise: a group and its divisions).
MULTI_COMPANY_PLANS = ("advisory", "enterprise")
ACCOUNT_DETAIL_FIELDS = ("name", "contact_name", "contact_email", "contact_phone",
                         "contact_user_id", "billing_email", "vat_number", "notes",
                         "language",   # S64 (D-167): the language we write to the account in
                         # D-170: the client company's identity (KYC).
                         "legal_name", "legal_form", "enterprise_number", "country",
                         "address_street", "address_postcode", "address_city", "phone")


def _one(rows) -> dict | None:
    return rows[0] if rows else None


def get_account(account_id: str | None) -> dict | None:
    if not account_id:
        return None
    try:
        return _one(get_supabase_admin().table("accounts").select("*")
                    .eq("id", account_id).limit(1).execute().data)
    except Exception as e:
        print(f"Could not load account: {e}")
        return None


def account_for_user(user_id: str | None) -> dict | None:
    """The account this person manages (owns), if any. An invited colleague
    has none: they work in companies of someone else's account."""
    if not user_id:
        return None
    try:
        return _one(get_supabase_admin().table("accounts").select("*")
                    .eq("owner_user_id", user_id).limit(1).execute().data)
    except Exception as e:
        print(f"Could not load account: {e}")
        return None


def account_for_client(client_id: str | None) -> dict | None:
    """The account a company belongs to: whose plan applies to it."""
    if not client_id:
        return None
    try:
        c = _one(get_supabase_admin().table("clients").select("account_id, user_id")
                 .eq("id", client_id).limit(1).execute().data)
        if not c:
            return None
        return get_account(c.get("account_id")) or account_for_user(c.get("user_id"))
    except Exception as e:
        print(f"Could not load the company's account: {e}")
        return None


def ensure_account(user_id: str, plan: str | None = None, name: str | None = None) -> dict | None:
    """The person's account, opened if they have none (a self sign-up, or
    anyone about to create a company). Named after the email's domain until
    an admin or the company setup gives it a better name."""
    existing = account_for_user(user_id)
    if existing:
        return existing
    admin = get_supabase_admin()
    try:
        p = _one(admin.table("profiles").select("email").eq("id", user_id).limit(1).execute().data) or {}
        domain = (p.get("email") or "").split("@")[-1] or "New account"
        row = {"name": (name or domain).strip() or domain,
               "plan": plan if plan in SUBSCRIPTION_TIERS else "professional",
               "status": "registered", "owner_user_id": user_id}
        acc = _one(admin.table("accounts").insert(row).execute().data)
    except Exception as e:
        # A second tab opening it at the same moment: the unique owner wins.
        acc = account_for_user(user_id)
        if not acc:
            print(f"Could not open an account: {e}")
            return None
        return acc
    try:
        admin.table("account_periods").insert({
            "account_id": acc["id"], "plan": acc["plan"], "status": acc["status"],
            "starts_at": acc["created_at"], "note": "Account opened", "changed_by": user_id,
        }).execute()
        # Companies this person created before having an account.
        admin.table("clients").update({"account_id": acc["id"]}) \
            .eq("user_id", user_id).is_("account_id", "null").execute()
    except Exception as e:
        print(f"Could not finish opening the account: {e}")
    return acc


def account_company_ids(account_id: str) -> list[str]:
    try:
        return [c["id"] for c in get_supabase_admin().table("clients").select("id")
                .eq("account_id", account_id).execute().data or []]
    except Exception:
        return []


def _audit_account(account_id: str, summary: str, subtype: str, by: str | None,
                   metadata: dict | None = None) -> None:
    for cid in account_company_ids(account_id):
        log_audit_event(cid, "plan", summary, user_id=by, event_subtype=subtype,
                        metadata=metadata)


def change_account(account_id: str, *, plan: str | None = None, status: str | None = None,
                   trial_ends_at: datetime | None = None, note: str | None = None,
                   by: str | None = None, billing_cycle: str | None = None) -> tuple[bool, str | None]:
    """Change the plan and/or status: closes the open period, opens the next.
    Returns (ok, error message).

    S74: billing_cycle ('monthly' / 'yearly') is kept as it is unless given;
    '' clears it. A change of cycle alone opens a new period too, so a yearly
    term counts from the day it was chosen.

    A trial always has an end date: `trial_ends_at`, else the current one if
    still ahead, else TRIAL_DAYS from now. Setting a later date on a trial
    (running or ended) is how it is extended. Leaving a multi-company plan
    while the account holds several companies is refused (see set_user_tier's
    old note: picking which companies to drop is the customer's decision)."""
    acc = get_account(account_id)
    if not acc:
        return False, "Account not found."
    new_plan = plan or acc["plan"]
    new_status = status or acc["status"]
    if new_plan not in SUBSCRIPTION_TIERS:
        return False, "Unknown plan."
    if new_status not in ACCOUNT_STATUSES:
        return False, "Unknown status."
    new_cycle = acc.get("billing_cycle") if billing_cycle is None else (billing_cycle or None)
    if new_cycle not in (None, "monthly", "yearly"):
        return False, "Unknown billing cycle."
    now = datetime.now(timezone.utc)

    ends = None
    if new_status == "trial":
        current = None
        if acc.get("trial_ends_at"):
            try:
                current = datetime.fromisoformat(acc["trial_ends_at"].replace("Z", "+00:00"))
            except ValueError:
                current = None
        ends = trial_ends_at or (current if current and current > now and acc["status"] == "trial"
                                 else now + timedelta(days=TRIAL_DAYS))
    def _minute(v):
        if not v:
            return None
        d = v if isinstance(v, datetime) else datetime.fromisoformat(v.replace("Z", "+00:00"))
        return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M")

    same_trial = new_status != "trial" or _minute(ends) == _minute(
        acc.get("trial_ends_at") if acc["status"] == "trial" else None)
    if ((new_plan, new_status, new_cycle) == (acc["plan"], acc["status"], acc.get("billing_cycle"))
            and same_trial):
        return True, None                       # nothing changes

    if acc["plan"] in MULTI_COMPANY_PLANS and new_plan not in MULTI_COMPANY_PLANS:
        n = len(account_company_ids(account_id))
        if n > 1:
            return False, (f"This account has {n} companies. {SUBSCRIPTION_TIERS[new_plan]} holds "
                           "one: move or remove the others first.")

    admin = get_supabase_admin()
    try:
        admin.table("account_periods").update({"ends_at": now.isoformat()}) \
            .eq("account_id", account_id).is_("ends_at", "null").execute()
        admin.table("account_periods").insert({
            "account_id": account_id, "plan": new_plan, "status": new_status,
            "trial_ends_at": ends.isoformat() if ends else None,
            "starts_at": now.isoformat(), "note": (note or "").strip() or None, "changed_by": by,
            "billing_cycle": new_cycle,
        }).execute()
        upd = {"plan": new_plan, "status": new_status, "billing_cycle": new_cycle,
               "updated_at": now.isoformat()}
        if ends:
            upd["trial_ends_at"] = ends.isoformat()
        admin.table("accounts").update(upd).eq("id", account_id).execute()
    except Exception as e:
        print(f"Could not change the account: {e}")
        return False, "Could not save."

    parts = []
    if new_plan != acc["plan"]:
        parts.append(f"plan {SUBSCRIPTION_TIERS[acc['plan']]} → {SUBSCRIPTION_TIERS[new_plan]}")
    if new_status != acc["status"]:
        parts.append(f"status {ACCOUNT_STATUSES[acc['status']]} → {ACCOUNT_STATUSES[new_status]}")
    if new_cycle != acc.get("billing_cycle"):
        parts.append(f"billing {acc.get('billing_cycle') or 'not set'} → {new_cycle or 'not set'}")
    if ends:
        parts.append(f"trial until {ends.strftime('%d %b %Y')}")
    _audit_account(account_id, "Subscription: " + ", ".join(parts) + (f" ({note})" if note else ""),
                   "subscription_changed", by,
                   {"plan": new_plan, "status": new_status, "billing_cycle": new_cycle,
                    "trial_ends_at": ends.isoformat() if ends else None})
    return True, None


def billing_since(account_id: str | None) -> datetime | None:
    """S74: when the account's current billing cycle was chosen — the start of
    the earliest period in the unbroken run of periods with the same plan,
    status and cycle as now (a note or a trial date change doesn't restart a
    yearly term). None when unknown."""
    if not account_id:
        return None
    try:
        rows = get_supabase_admin().table("account_periods") \
            .select("plan, status, billing_cycle, starts_at").eq("account_id", account_id) \
            .order("starts_at", desc=True).limit(50).execute().data or []
    except Exception as e:
        print(f"Could not load the account's periods: {e}")
        return None
    if not rows:
        return None
    head = (rows[0]["plan"], rows[0]["status"], rows[0].get("billing_cycle"))
    start = rows[0]["starts_at"]
    for r in rows[1:]:
        if (r["plan"], r["status"], r.get("billing_cycle")) != head:
            break
        start = r["starts_at"]
    try:
        return datetime.fromisoformat(start.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


# ── Blocking an account (D-217) ───────────────────────────────────────────
# Fraud, a payment with a stolen card: the account goes to 'blocked' (with
# the reason, dated, in its history like any status change), its owner can
# no longer sign in (a ban at the login service, which also ends open
# sessions at their next token refresh), and no email goes to its companies.
# Nothing is deleted: the data may be needed as evidence. Unblocking lifts
# the ban and sets the status chosen.

BAN_FOREVER = "876000h"   # 100 years: GoTrue's way of saying "until lifted"


def _set_ban(user_id: str | None, banned: bool) -> bool:
    if not user_id:
        return False
    try:
        get_supabase_admin().auth.admin.update_user_by_id(
            user_id, {"ban_duration": BAN_FOREVER if banned else "none"})
        return True
    except Exception as e:
        print(f"Could not {'ban' if banned else 'unban'} {user_id}: {e}")
        return False


def block_account(account_id: str, reason: str, by: str | None = None) -> tuple[bool, str | None]:
    reason = (reason or "").strip()
    if not reason:
        return False, "Give the reason for blocking."
    acc = get_account(account_id)
    if not acc:
        return False, "Account not found."
    if acc["status"] == "blocked":
        return True, None
    ok, err = change_account(account_id, status="blocked", note=f"Blocked: {reason}", by=by)
    if not ok:
        return False, err
    if not _set_ban(acc.get("owner_user_id"), True):
        return True, ("Blocked, but the owner's sign-in could not be stopped at the login "
                      "service. The app still refuses the account; try again to add the ban.")
    return True, None


def unblock_account(account_id: str, status: str, reason: str = "",
                    by: str | None = None) -> tuple[bool, str | None]:
    if status not in ACCOUNT_STATUSES or status == "blocked":
        return False, "Choose the status to give the account back."
    acc = get_account(account_id)
    if not acc:
        return False, "Account not found."
    note = "Unblocked" + (f": {reason.strip()}" if (reason or "").strip() else "")
    ok, err = change_account(account_id, status=status, note=note, by=by)
    if not ok:
        return False, err
    if not _set_ban(acc.get("owner_user_id"), False):
        return True, "Unblocked, but the owner's sign-in ban could not be lifted. Try again."
    return True, None


def blocked_client_ids() -> set[str]:
    """Companies of blocked accounts: the email jobs leave them out."""
    try:
        sb = get_supabase_admin()
        accs = [a["id"] for a in sb.table("accounts").select("id").eq("status", "blocked")
                .execute().data or []]
        if not accs:
            return set()
        return {c["id"] for c in sb.table("clients").select("id").in_("account_id", accs)
                .execute().data or []}
    except Exception as e:
        print(f"Could not list blocked companies: {e}")
        return set()


def update_account_details(account_id: str, fields: dict, by: str | None = None) -> bool:
    """Name, contract contact, billing email, VAT number, notes."""
    row = {k: ((v or "").strip() or None) if isinstance(v, str) or v is None else v
           for k, v in fields.items() if k in ACCOUNT_DETAIL_FIELDS}
    if "name" in row and not row["name"]:
        row.pop("name")
    if not row:
        return True
    row["updated_at"] = datetime.now(timezone.utc).isoformat()
    try:
        get_supabase_admin().table("accounts").update(row).eq("id", account_id).execute()
        _audit_account(account_id, "Account details updated: " +
                       ", ".join(k.replace("_", " ") for k in row if k != "updated_at"),
                       "account_details", by)
        return True
    except Exception as e:
        print(f"Could not update the account: {e}")
        return False


def load_account_periods(account_id: str) -> list[dict]:
    """The history, newest first."""
    try:
        return get_supabase_admin().table("account_periods").select("*") \
            .eq("account_id", account_id).order("starts_at", desc=True) \
            .order("created_at", desc=True).execute().data or []
    except Exception as e:
        print(f"Could not load the account history: {e}")
        return []


def load_accounts() -> list[dict]:
    """Back office: every account, newest first."""
    try:
        return get_supabase_admin().table("accounts").select("*") \
            .order("created_at", desc=True).execute().data or []
    except Exception as e:
        print(f"Could not load accounts: {e}")
        return []


def expire_account_trial_if_due(acc: dict | None) -> dict | None:
    """A trial past its end date becomes 'expired' — stored, with its period."""
    if not acc or acc.get("status") != "trial" or not acc.get("trial_ends_at"):
        return acc
    try:
        ends = datetime.fromisoformat(acc["trial_ends_at"].replace("Z", "+00:00"))
    except ValueError:
        return acc
    if ends > datetime.now(timezone.utc):
        return acc
    ok, _ = change_account(acc["id"], status="expired", note="The free trial ended")
    return {**acc, "status": "expired"} if ok else acc


# ── The person-level names, kept for their callers ───────────────────────
# Each acts on the account the person owns (opened if needed).

def start_trial(user_id: str, tier: str | None = None,
                since: datetime | str | None = None) -> bool:
    """Start the account's one free trial, TRIAL_DAYS days. Only from
    'registered': an expired trial does not restart, and an invited
    colleague starts none (they own no account).

    `tier`: the plan chosen at sign-up (D-126). Without one — the free
    check's "Start free trial" button — the account's plan is kept.

    `since` (D-211): count the trial from this moment, the sign-up, not from
    now — so an account that signed up long ago and only logs in now gets
    what is left of its 14 days, or none: it goes straight to 'expired'."""
    acc = ensure_account(user_id, plan=tier)
    if not acc or acc["status"] != "registered":
        return False
    plan = tier if tier in SUBSCRIPTION_TIERS else None
    ends = None
    if since:
        start = since if isinstance(since, datetime) else datetime.fromisoformat(
            str(since).replace("Z", "+00:00"))
        ends = start + timedelta(days=TRIAL_DAYS)
        if ends <= datetime.now(timezone.utc):
            ok, _ = change_account(acc["id"], status="expired", plan=plan,
                                   note=f"The {TRIAL_DAYS}-day free trial, counted from sign-up "
                                        f"on {start:%d %b %Y}, had already ended", by=user_id)
            return False
    ok, _ = change_account(acc["id"], status="trial", plan=plan, trial_ends_at=ends,
                           note=f"Started the {TRIAL_DAYS}-day free trial", by=user_id)
    return ok


def expire_trial_if_due(profile: dict) -> dict:
    """The profile as get_user_profile returns it, with its account's trial
    expired if due (S59: the trial is the account's)."""
    acc = profile.get("account")
    if not acc:
        return profile
    acc2 = expire_account_trial_if_due(acc)
    if acc2 is acc:
        return profile
    return {**profile, "account": acc2, "subscription_status": acc2["status"]}


def set_subscription_status(target_user_id: str, status: str,
                            trial_ends_at: datetime | None = None,
                            note: str | None = None) -> bool:
    """Set the status of the account this person owns (opened if needed)."""
    acc = ensure_account(target_user_id)
    if not acc:
        return False
    ok, _ = change_account(acc["id"], status=status, trial_ends_at=trial_ends_at,
                           note=note, by=session_user_id())
    return ok


def save_pending_result(user_id: str, pending_result: dict | None) -> bool:
    """The free check result an account came with, or None to clear it."""
    try:
        get_supabase_admin().table("profiles").update(
            {"pending_result": pending_result}
        ).eq("id", user_id).execute()
        return True
    except Exception as e:
        print(f"Could not save the free check result: {e}")
        return False


def save_signup_source(user_id: str, source: str | None) -> None:
    """Where an account came from, when it was created outside the app's own
    signup form (S49 part 2: the public app's one form)."""
    if not source:
        return
    try:
        get_supabase_admin().table("profiles").update(
            {"signup_source": str(source)[:40]}
        ).eq("id", user_id).is_("signup_source", "null").execute()
    except Exception as e:
        print(f"Could not save signup source: {e}")


def mark_leads_converted(email: str, user_id: str) -> None:
    """Link leads given with this email to the account that signed up."""
    try:
        get_supabase_admin().table("leads").update(
            {"converted_profile_id": user_id}
        ).eq("email", email.strip().lower()).is_("converted_profile_id", "null").execute()
    except Exception as e:
        print(f"Could not link leads: {e}")


def record_funnel_event(event: str, tool: str | None = None,
                        source: str | None = None, utm: dict | None = None) -> None:
    """Counts for the funnel (D-115). Never blocks the caller. D-180: utm,
    the visitor's utm_* tags (analytics.utm_from_params), when there are any."""
    try:
        params = {"p_event": event, "p_tool": tool, "p_source": source}
        if utm:
            params["p_utm"] = utm
        get_supabase_admin().rpc("record_funnel_event", params).execute()
    except Exception as e:
        print(f"Could not record funnel event: {e}")


def load_funnel_events(since: str | None = None, limit: int = 2000) -> list[dict]:
    """D-176: every event recorded with record_funnel_event, raw — the
    event name, tool, and whatever &src=/?check=/?signup= travelled with
    it. Read back fresh here; nothing before this summarised them."""
    try:
        q = get_supabase_admin().table("funnel_events") \
            .select("event, tool, source, visit, variant, created_at") \
            .order("created_at", desc=True).limit(limit)
        if since:
            q = q.gte("created_at", since)
        return q.execute().data or []
    except Exception as e:
        print(f"Could not load funnel events: {e}")
        return []


def load_leads(since: str | None = None, limit: int = 1000) -> list[dict]:
    """D-176: every email a free check or quiz collected, what it was given
    for, and whether it later became an account."""
    try:
        q = get_supabase_admin().table("leads") \
            .select("tool, source, marketing_consent, converted_profile_id, created_at") \
            .order("created_at", desc=True).limit(limit)
        if since:
            q = q.gte("created_at", since)
        return q.execute().data or []
    except Exception as e:
        print(f"Could not load leads: {e}")
        return []


def get_user_profile(user_id: str) -> dict:
    """Get profile for a user including role."""
    try:
        supabase = get_supabase_admin()
        res = supabase.table("profiles") \
            .select("*") \
            .eq("id", user_id) \
            .single() \
            .execute()
        profile = res.data or {}
    except Exception:
        return {}
    # S59: the plan, status and trial are the account's. They are laid over
    # the profile's old columns (no longer written) so every reader of
    # subscription_tier / subscription_status / trial_ends_at gets the
    # account's values; `account` is the account itself, or None for a
    # person who owns none (an invited colleague).
    acc = account_for_user(user_id) if profile else None
    profile["account"] = acc
    if acc:
        profile.update(subscription_tier=acc["plan"], subscription_status=acc["status"],
                       trial_ends_at=acc.get("trial_ends_at"))
    return profile


def is_admin(user_id: str) -> bool:
    """Check if a user has admin role."""
    try:
        r = get_supabase_admin().table("profiles").select("role").eq("id", user_id) \
            .limit(1).execute().data
        return bool(r) and r[0].get("role") == "admin"
    except Exception:
        return False


def get_all_profiles() -> list[dict]:
    """Get all user profiles — admin only."""
    try:
        supabase = get_supabase_admin()
        res = supabase.table("profiles") \
            .select("*") \
            .order("created_at", desc=True) \
            .execute()
        return res.data or []
    except Exception:
        return []


def set_dismissed_tips(user_id: str, tips: list[str]) -> bool:
    """The page tips this user has closed (usability audit batch 3). Service
    role, like update_user_profile below; the caller passes its own id."""
    try:
        get_supabase_admin().table("profiles")             .update({"dismissed_tips": sorted(set(tips))}).eq("id", user_id).execute()
        return True
    except Exception as e:
        print(f"Could not save dismissed tips: {e}")
        return False


def update_user_profile(
    user_id: str, full_name: str | None = None, ui_language: str | None = None,
) -> bool:
    """A user updating their own name / interface language.

    Service role, same as every other profiles access in this file
    (get_user_profile, get_all_profiles) — not because this needs to bypass
    RLS for a stranger's row (the caller only ever passes their own
    user_id), but because that is the only client this table has ever been
    read or written through here, and introducing a second, RLS-scoped path
    for just this one write is a new, untested code path for no benefit.
    """
    try:
        update = {}
        if full_name is not None:
            update["full_name"] = full_name
        if ui_language is not None:
            update["ui_language"] = ui_language
        if not update:
            return True
        get_supabase_admin().table("profiles") \
            .update(update).eq("id", user_id).execute()
        return True
    except Exception as e:
        print(f"Could not update profile: {e}")
        return False


# Append-only, same rule as every other client-facing vocabulary in this
# file: a client row can already hold a value, and renaming or removing one
# orphans it.
SUBSCRIPTION_TIERS = {
    "professional": "Professional",
    "advisory":     "Advisory",
    # D-126: the website's plans. Starter and Professional are chosen at
    # sign-up; Enterprise is set by an admin after "contact us".
    "starter":      "Starter",
    "enterprise":   "Enterprise",
}

# What the sign-up form offers, in the website's order (D-126). Advisory is
# not here: consultants ask for it from inside the app.
SIGNUP_PLANS = ("starter", "professional")

ROLES = {
    # "client", not "user" — matches the column's actual default in the
    # database (verified directly against information_schema before
    # writing this), not a guessed value.
    "client": "Client",
    "admin":  "Admin",
}


def set_user_tier(target_user_id: str, tier: str) -> tuple[bool, str | None]:
    """Admin: set a user's subscription tier. Returns (ok, error_message).

    No billing integration exists yet (S43) — this is how a tier is
    actually assigned today, by an admin, by hand. Not audit-logged: see
    set_user_role for why (no company_id to attach an account-level action
    to; log_audit_event's whole design is per-company).

    Upgrading (anything -> advisory) is unguarded: Professional's one-
    client shape is a subset of what Advisory allows, so nothing about the
    account can become invalid by gaining room.

    Downgrading TO professional from advisory is blocked here — not just
    disabled in the page, so no other future caller can do this by
    accident either — whenever the account has more than one client.
    Professional has no client selector anywhere in the app (every page
    that assumes one client uses .single() or clients[0]); silently
    picking one client to keep and orphaning the rest is a data-loss
    decision no admin action should make silently, and the alternative —
    asking which one to keep, right here — is still guessing at something
    only the client actually knows the answer to. Refused instead.

    Multi-user (S38, workspace_members) turned out not to need a guard
    here after all. workspace_members is keyed by client_id, not by the
    owner's tier — a Professional account's one client can carry team
    members exactly like an Advisory account's can (the sprint is called
    "Multi-user for Professional" for a reason; D-90's own reasoning
    against tier-gating things nothing prices yet applies here too).
    Downgrading Advisory -> Professional neither creates nor removes a
    membership row, so there is nothing about workspace_members for this
    function to check.
    """
    # S59: the plan is the account's; the guard above lives in change_account.
    if tier not in SUBSCRIPTION_TIERS:
        return False, "Unknown plan."
    acc = ensure_account(target_user_id)
    if not acc:
        return False, "Could not save."
    return change_account(acc["id"], plan=tier, by=session_user_id())


def set_user_role(target_user_id: str, role: str) -> bool:
    """Admin: promote or demote a user's role.

    The ONLY code path in this repo that ever writes profiles.role — every
    admin account until now was made one by hand, directly in the
    database. The caller (pages_admin/users.py) is responsible for refusing
    to let an admin demote their own account; nothing here stops that,
    because nothing here knows who is calling it.
    """
    if role not in ROLES:
        return False
    try:
        get_supabase_admin().table("profiles") \
            .update({"role": role}).eq("id", target_user_id).execute()
        return True
    except Exception as e:
        print(f"Could not set role for {target_user_id}: {e}")
        return False


# ── Workspace members (S38) and roles (S54) ─────────────────────
# Real multi-user access: a second person gets access to a client's data,
# not just a name in a list. The RLS half lives in the database —
# client_role(), has_client_access() (read), can_edit_client() (write),
# is_client_admin() (people and roles); see migration_s54_groups_roles.sql.
# This section is the app-layer half: who gets invited, with which role,
# and how an invite turns into access.
#
# S54 roles, one per person per company: admin (people, roles, settings and
# everything a contributor does), contributor (the compliance work),
# read_only (sees everything, changes nothing). The company's owner is
# always admin. Every change to who has access is written to audit_log.

CLIENT_ROLES = {
    "admin":       "Admin",
    "contributor": "Contributor",
    "read_only":   "Read-only",
}
CLIENT_ROLE_HELP = {
    "admin":       "Manages people, roles and settings, and does everything a contributor does.",
    "contributor": "Does the compliance work: edits data, generates and adopts documents, handles tasks and incidents.",
    "read_only":   "Sees everything, changes nothing — for an auditor, the DPO, a manager or the board.",
}
_ROLE_RANK = {"owner": 0, "admin": 1, "contributor": 2, "read_only": 3}


def role_label(role: str | None) -> str:
    return "Owner" if role == "owner" else CLIENT_ROLES.get(role or "", "—")


def can_edit(role: str | None) -> bool:
    """The app-side mirror of can_edit_client(): owner, admin, contributor."""
    return role in ("owner", "admin", "contributor")


def can_manage_people(role: str | None) -> bool:
    """The app-side mirror of is_client_admin()."""
    return role in ("owner", "admin")


def _role_on_client(user_id: str, client_id: str) -> str | None:
    """This user's role on one company, through owner, company membership or
    group membership — the strongest wins. Service role, so it answers for
    any user; it is the same rule as client_role() in the database."""
    admin = get_supabase_admin()
    c = admin.table("clients").select("user_id").eq("id", client_id).limit(1).execute().data
    if not c:
        return None
    if c[0]["user_id"] == user_id:
        return "owner"
    roles = [r["role"] for r in (admin.table("workspace_members").select("role")
             .eq("client_id", client_id).eq("member_user_id", user_id)
             .eq("status", "active").execute().data or [])]
    g = admin.table("client_groups").select("id").eq("owner_user_id", c[0]["user_id"]) \
        .limit(1).execute().data
    if g:
        roles += [r["role"] for r in (admin.table("group_members").select("role")
                  .eq("group_id", g[0]["id"]).eq("member_user_id", user_id)
                  .eq("status", "active").execute().data or [])]
    return min(roles, key=_ROLE_RANK.get) if roles else None


def _invite_language(member_user_id: str | None, invited_by: str | None) -> str | None:
    """D-168. The language of an invite email. Someone who has used RECOSA
    reads it in their own; a new colleague in the inviter's, which also
    becomes their interface language until they change it. None: let the
    email look it up."""
    if member_user_id and not never_signed_in(member_user_id):
        return None
    try:
        p = (get_supabase_admin().table("profiles").select("ui_language")
             .eq("id", invited_by).limit(1).execute().data) if invited_by else None
        lang = (p[0].get("ui_language") if p else None) or None
        if lang and member_user_id:
            get_supabase_admin().table("profiles").update({"ui_language": lang}) \
                .eq("id", member_user_id).execute()
        return lang
    except Exception as e:
        print(f"Could not find the invite's language: {e}")
        return None


def _email_of(user_id: str | None) -> str:
    if not user_id:
        return "someone"
    try:
        p = get_supabase_admin().table("profiles").select("email") \
            .eq("id", user_id).limit(1).execute().data
        return p[0]["email"] if p else "someone"
    except Exception:
        return "someone"


# ── Invites with a set-password link (D-146) ─────────────────────────────
# An invited colleague with no RECOSA account gets one at once — no plan, no
# trial of their own (the on_auth_user_created trigger makes the profile) —
# and the invite email carries a one-time link to choose their own password.
# Nobody else ever sees or sets it. The link comes back to the app as
# ?token_hash=…&type=invite (a new account) or type=recovery (an account
# that exists but has never been used, on Resend), and app.py shows the
# "Choose your password" screen.

def _account_for_invite(email: str) -> tuple[str | None, str | None]:
    """(user_id, set-password link) for an invited email. An account that
    already exists and has been used gets no link: they just log in."""
    admin = get_supabase_admin()
    base = (os.environ.get("APP_BASE_URL") or "").rstrip("/")
    existing = admin.table("profiles").select("id").ilike("email", email).limit(1).execute().data
    try:
        if not existing:
            res = admin.auth.admin.generate_link({"type": "invite", "email": email})
            uid = res.user.id if res.user else None
            if uid:
                try:
                    admin.table("profiles").update({"signup_source": "invite"}).eq("id", uid).execute()
                except Exception:
                    pass
            return uid, (f"{base}/?token_hash={res.properties.hashed_token}&type=invite"
                         if base else None)
        uid = existing[0]["id"]
        if never_signed_in(uid):
            res = admin.auth.admin.generate_link({"type": "recovery", "email": email})
            return uid, (f"{base}/?token_hash={res.properties.hashed_token}&type=recovery"
                         if base else None)
        return uid, None
    except Exception as e:
        print(f"Could not prepare the account for {email}: {e}")
        return (existing[0]["id"] if existing else None), None


def never_signed_in(user_id: str | None) -> bool:
    """True for an account that has never logged in (an invite not taken
    up yet)."""
    if not user_id:
        return True
    try:
        u = get_supabase_admin().auth.admin.get_user_by_id(user_id).user
        return not getattr(u, "last_sign_in_at", None)
    except Exception:
        return False


EMAILS_OFF = ("RECOSA's emails are switched off, so no email was sent. Ask them to open "
              "RECOSA, click \"Forgot your password?\" and enter this email address: they'll "
              "get a link to choose a password.")


def resend_invite(email: str, place_name: str, invited_by: str) -> tuple[bool, str | None]:
    """A fresh set-password link for someone who has not logged in yet."""
    uid, link = _account_for_invite(email.strip().lower())
    from email_sender import send_workspace_invite
    if not send_workspace_invite(email, place_name, _email_of(invited_by), set_password_url=link,
                                 lang=_invite_language(uid, invited_by)):
        return False, EMAILS_OFF
    return True, None


def invite_workspace_member(
    client_id: str, invited_by: str, email: str, role: str = "contributor",
) -> tuple[bool, str | None]:
    """Grant a client to another person by email, with a role. Returns
    (ok, error).

    If that email already has a profiles row, access is immediate
    (status='active', member_user_id set) — no separate accept step.
    Nothing in this product asks someone to confirm being given access to
    something (S33's admin tier assignment does not either), and adding
    one here would be a second UI surface for a case that does not need
    it. If the email has no account yet, the row is recorded by
    invited_email alone and claimed automatically the first time that
    person logs in (claim_pending_invites), the moment their profiles row
    exists to attach it to.

    Service-role: RLS's workspace_members_insert policy already refuses
    this for anyone who is not an admin of the client, but a member being
    told "you don't have permission" by a raw PostgREST error is worse
    than this function checking the same thing and returning a plain
    string. Not double-guessing RLS — trusting it, and translating its
    refusal into words.
    """
    email = email.strip().lower()
    if not email:
        return False, "Enter an email address."
    if role not in CLIENT_ROLES:
        return False, "Unknown role."
    try:
        admin = get_supabase_admin()
        if not can_manage_people(_role_on_client(invited_by, client_id)):
            return False, "Only an admin of this company can invite people."
        client_rows = admin.table("clients").select("company_name") \
            .eq("id", client_id).limit(1).execute().data
        client_name = (client_rows[0].get("company_name") if client_rows else None) or "your account"

        # D-146: an account (and a set-password link) for a new colleague.
        member_user_id, set_pw = _account_for_invite(email)

        admin.table("workspace_members").upsert({
            "client_id": client_id,
            "invited_email": email,
            "invited_by": invited_by,
            "member_user_id": member_user_id,
            "role": role,
            "status": "active" if member_user_id else "pending",
            "activated_at": (
                datetime.now(timezone.utc).isoformat() if member_user_id else None
            ),
        }, on_conflict="client_id,invited_email").execute()

        log_audit_event(
            client_id, "team", f"Invited {email} as {CLIENT_ROLES[role]}",
            user_id=invited_by, event_subtype="member_invited",
            metadata={"email": email, "role": role},
        )

        from email_sender import send_workspace_invite
        if not send_workspace_invite(email, client_name, _email_of(invited_by),
                                     set_password_url=set_pw,
                                     lang=_invite_language(member_user_id, invited_by)):
            return True, EMAILS_OFF

        return True, None
    except Exception as e:
        print(f"Could not invite {email} to {client_id}: {e}")
        return False, "Could not send the invite."


def list_workspace_members(client_id: str) -> list[dict]:
    """Every membership row for a client, owner and pending invites alike.

    Joined against profiles for a name where claimed — an unclaimed
    invite has nothing to join against yet, and invited_email is the only
    thing there is to show for it.
    """
    try:
        rows = get_supabase_admin().table("workspace_members") \
            .select("*").eq("client_id", client_id) \
            .order("created_at").execute().data or []
        _add_display_names(rows)
        return rows
    except Exception as e:
        print(f"Could not load members for {client_id}: {e}")
        return []


def _add_display_names(rows: list[dict]) -> None:
    ids = [r["member_user_id"] for r in rows if r.get("member_user_id")]
    profiles = {}
    if ids:
        for p in (get_supabase_admin().table("profiles")
                  .select("id, email, full_name").in_("id", ids)
                  .execute().data or []):
            profiles[p["id"]] = p
    for r in rows:
        p = profiles.get(r.get("member_user_id")) or {}
        r["display_name"] = p.get("full_name") or r["invited_email"]


def set_workspace_member_role(
    member_row_id: str, role: str, acting_user_id: str,
) -> tuple[bool, str | None]:
    """Change someone's role on one company. RLS (is_client_admin) decides
    whether the caller may; the update returns no row when it may not."""
    if role not in CLIENT_ROLES:
        return False, "Unknown role."
    try:
        res = get_supabase().table("workspace_members").update({"role": role}) \
            .eq("id", member_row_id).execute()
        if not res.data:
            return False, "Only an admin of this company can change roles."
        row = res.data[0]
        log_audit_event(
            row["client_id"], "team",
            f"Changed {row['invited_email']}'s role to {CLIENT_ROLES[role]}",
            user_id=acting_user_id, event_subtype="member_role_changed",
            metadata={"email": row["invited_email"], "role": role},
        )
        return True, None
    except Exception as e:
        print(f"Could not change role on {member_row_id}: {e}")
        return False, "Only an admin of this company can change roles."


def remove_workspace_member(member_row_id: str, acting_user_id: str) -> bool:
    """Revoke access, or leave. RLS decides which of those this actually
    is — an admin can remove anyone on the company, a member can remove
    only their own row — this just issues the delete and lets the
    database refuse it if the caller has neither right."""
    try:
        res = get_supabase().table("workspace_members") \
            .delete().eq("id", member_row_id).execute()
        for row in res.data or []:
            left = row.get("member_user_id") == acting_user_id
            log_audit_event(
                row["client_id"], "team",
                f"{row['invited_email']} left" if left
                else f"Removed {row['invited_email']}",
                user_id=acting_user_id, event_subtype="member_removed",
                metadata={"email": row["invited_email"]},
            )
        return bool(res.data)
    except Exception as e:
        print(f"Could not remove membership {member_row_id}: {e}")
        return False


def claim_pending_invites(user_id: str, email: str) -> int:
    """Turn every pending invite to this email — to a company or to a group
    (S54) — into active access.

    Called once per login (app.py), right after the session is
    established and before the S37 zero-client welcome gate — a member
    whose invite claims here must not be shown "create your first
    client" for having zero clients of their OWN. Service-role: this is
    an account-lifecycle write in the same trust tier as
    create_user_profile(), not something RLS needs to arbitrate, since
    the only fact being asserted is "this email belongs to this user_id,"
    which only Supabase Auth actually knows.
    """
    claimed = 0
    row = {
        "member_user_id": user_id,
        "status": "active",
        "activated_at": datetime.now(timezone.utc).isoformat(),
    }
    for table in ("workspace_members", "group_members"):
        try:
            res = get_supabase_admin().table(table).update(row) \
                .ilike("invited_email", email.strip()) \
                .is_("member_user_id", "null").execute()
            claimed += len(res.data or [])
        except Exception as e:
            print(f"Could not claim {table} invites for {email}: {e}")
    return claimed


def load_accessible_clients(user_id: str) -> list[dict]:
    """Every client this account can work on: owned, through a company
    membership, or through a group (S54).

    NOT a replacement for load_clients(), which stays owned-only on
    purpose — tier_gates.client_limit_reached() must keep counting only
    what this account owns, never what it has been given access to.
    This is the broader question the UI needs answered instead: which
    clients show up to work on at all. Each row carries role: "owner",
    "admin", "contributor" or "read_only" — the strongest this account
    holds on it.
    """
    try:
        supabase = get_supabase()
        owned = supabase.table("clients").select("*") \
            .eq("user_id", user_id).order("company_name").execute().data or []
        by_id = {c["id"]: {**c, "role": "owner"} for c in owned}

        def _grant(client: dict, role: str):
            cur = by_id.get(client["id"])
            if cur is None or _ROLE_RANK[role] < _ROLE_RANK[cur["role"]]:
                by_id[client["id"]] = {**client, "role": role}

        member_rows = supabase.table("workspace_members").select("client_id, role") \
            .eq("member_user_id", user_id).eq("status", "active").execute().data or []
        role_by_client = {r["client_id"]: r["role"] for r in member_rows}
        if role_by_client:
            for c in supabase.table("clients").select("*") \
                    .in_("id", list(role_by_client)).execute().data or []:
                _grant(c, role_by_client[c["id"]])

        for gm in supabase.table("group_members").select("group_id, role") \
                .eq("member_user_id", user_id).eq("status", "active").execute().data or []:
            g = supabase.table("client_groups").select("owner_user_id") \
                .eq("id", gm["group_id"]).limit(1).execute().data
            if not g:
                continue
            for c in supabase.table("clients").select("*") \
                    .eq("user_id", g[0]["owner_user_id"]).execute().data or []:
                _grant(c, gm["role"])

        return sorted(by_id.values(), key=lambda c: (
            c["role"] != "owner", (c.get("company_name") or "").lower()))
    except Exception as e:
        _st().error(f"Could not load accessible clients: {e}")
        return []


# ── Groups (S54) ──────────────────────────────────────────────────
# A group is one Enterprise owner's account: every company that owner owns
# belongs to it, including companies added later. A group member gets their
# role on all of them. Group changes are audited on every company of the
# group, so each company's trail is complete on its own.

def get_owned_group(user_id: str) -> dict | None:
    try:
        rows = get_supabase().table("client_groups").select("*") \
            .eq("owner_user_id", user_id).limit(1).execute().data
        return rows[0] if rows else None
    except Exception as e:
        print(f"Could not load group for {user_id}: {e}")
        return None


def load_member_groups(user_id: str) -> list[dict]:
    """Groups this account belongs to, owned first. Each carries role
    ("owner" or the member role)."""
    out = []
    owned = get_owned_group(user_id)
    if owned:
        out.append({**owned, "role": "owner"})
    try:
        supabase = get_supabase()
        for gm in supabase.table("group_members").select("group_id, role") \
                .eq("member_user_id", user_id).eq("status", "active").execute().data or []:
            g = supabase.table("client_groups").select("*") \
                .eq("id", gm["group_id"]).limit(1).execute().data
            if g and not (owned and g[0]["id"] == owned["id"]):
                out.append({**g[0], "role": gm["role"]})
    except Exception as e:
        print(f"Could not load groups for {user_id}: {e}")
    return out


def group_companies(group: dict) -> list[dict]:
    """The companies of a group: everything its owner owns."""
    try:
        return get_supabase().table("clients").select("*") \
            .eq("user_id", group["owner_user_id"]).order("company_name") \
            .execute().data or []
    except Exception as e:
        print(f"Could not load the group's companies: {e}")
        return []


def _group_company_ids(group_id: str) -> list[str]:
    """Service role: the group's companies, for audit rows."""
    admin = get_supabase_admin()
    g = admin.table("client_groups").select("owner_user_id").eq("id", group_id) \
        .limit(1).execute().data
    if not g:
        return []
    return [c["id"] for c in admin.table("clients").select("id")
            .eq("user_id", g[0]["owner_user_id"]).execute().data or []]


def _audit_group(group: dict, summary: str, user_id: str, subtype: str,
                 metadata: dict | None = None) -> None:
    for cid in _group_company_ids(group["id"]):
        log_audit_event(cid, "team", summary, user_id=user_id,
                        event_subtype=subtype, metadata=metadata)


def create_group(user_id: str, name: str) -> tuple[dict | None, str | None]:
    name = (name or "").strip()
    if not name:
        return None, "Give the group a name."
    try:
        res = get_supabase().table("client_groups").insert(
            {"owner_user_id": user_id, "name": name}).execute()
        group = res.data[0] if res.data else None
        if group:
            _audit_group(group, f"Created the group {name}", user_id, "group_created")
        return group, None
    except Exception as e:
        print(f"Could not create group: {e}")
        return None, "Could not create the group."


def rename_group(group: dict, name: str, user_id: str) -> bool:
    name = (name or "").strip()
    if not name or name == group["name"]:
        return False
    try:
        res = get_supabase().table("client_groups").update({"name": name}) \
            .eq("id", group["id"]).execute()
        if res.data:
            _audit_group(group, f"Renamed the group to {name}", user_id, "group_renamed",
                         {"from": group["name"], "to": name})
        return bool(res.data)
    except Exception as e:
        print(f"Could not rename group: {e}")
        return False


def list_group_members(group_id: str) -> list[dict]:
    try:
        rows = get_supabase_admin().table("group_members").select("*") \
            .eq("group_id", group_id).order("created_at").execute().data or []
        _add_display_names(rows)
        return rows
    except Exception as e:
        print(f"Could not load group members: {e}")
        return []


def invite_group_member(
    group: dict, invited_by: str, email: str, role: str = "contributor",
) -> tuple[bool, str | None]:
    """Give someone a role on every company of the group. Same shape as
    invite_workspace_member; RLS (group_role = admin) is the guard."""
    email = email.strip().lower()
    if not email:
        return False, "Enter an email address."
    if role not in CLIENT_ROLES:
        return False, "Unknown role."
    try:
        member_user_id, set_pw = _account_for_invite(email)      # D-146
        get_supabase().table("group_members").upsert({
            "group_id": group["id"],
            "invited_email": email,
            "invited_by": invited_by,
            "member_user_id": member_user_id,
            "role": role,
            "status": "active" if member_user_id else "pending",
            "activated_at": (
                datetime.now(timezone.utc).isoformat() if member_user_id else None
            ),
        }, on_conflict="group_id,invited_email").execute()
        _audit_group(group, f"Invited {email} to the group as {CLIENT_ROLES[role]}",
                     invited_by, "group_member_invited", {"email": email, "role": role})
        from email_sender import send_workspace_invite
        if not send_workspace_invite(email, group["name"], _email_of(invited_by),
                                     set_password_url=set_pw,
                                     lang=_invite_language(member_user_id, invited_by)):
            return True, EMAILS_OFF
        return True, None
    except Exception as e:
        print(f"Could not invite {email} to group {group['id']}: {e}")
        return False, "Only an admin of the group can invite people."


def set_group_member_role(
    group: dict, member_row_id: str, role: str, acting_user_id: str,
) -> tuple[bool, str | None]:
    if role not in CLIENT_ROLES:
        return False, "Unknown role."
    try:
        res = get_supabase().table("group_members").update({"role": role}) \
            .eq("id", member_row_id).execute()
        if not res.data:
            return False, "Only an admin of the group can change roles."
        email = res.data[0]["invited_email"]
        _audit_group(group, f"Changed {email}'s group role to {CLIENT_ROLES[role]}",
                     acting_user_id, "group_member_role_changed",
                     {"email": email, "role": role})
        return True, None
    except Exception as e:
        print(f"Could not change group role on {member_row_id}: {e}")
        return False, "Only an admin of the group can change roles."


def remove_group_member(group: dict, member_row_id: str, acting_user_id: str) -> bool:
    try:
        res = get_supabase().table("group_members").delete() \
            .eq("id", member_row_id).execute()
        for row in res.data or []:
            left = row.get("member_user_id") == acting_user_id
            _audit_group(group,
                         f"{row['invited_email']} left the group" if left
                         else f"Removed {row['invited_email']} from the group",
                         acting_user_id, "group_member_removed",
                         {"email": row["invited_email"]})
        return bool(res.data)
    except Exception as e:
        print(f"Could not remove group membership {member_row_id}: {e}")
        return False


# ── Audit helpers (S54) ───────────────────────────────────────────
# Account-level events (sign-in, plan) have no single company; they are
# written on every company the account can reach, so each company's trail
# says who came in and when.

def log_account_event(user_id: str, event_type: str, summary: str,
                      event_subtype: str | None = None,
                      metadata: dict | None = None,
                      owned_only: bool = False) -> None:
    try:
        admin = get_supabase_admin()
        ids = {c["id"] for c in admin.table("clients").select("id")
               .eq("user_id", user_id).execute().data or []}
        if not owned_only:
            ids |= {r["client_id"] for r in admin.table("workspace_members")
                    .select("client_id").eq("member_user_id", user_id)
                    .eq("status", "active").execute().data or []}
            for gm in admin.table("group_members").select("group_id") \
                    .eq("member_user_id", user_id).eq("status", "active").execute().data or []:
                ids |= set(_group_company_ids(gm["group_id"]))
        for cid in ids:
            log_audit_event(cid, event_type, summary, user_id=user_id,
                            event_subtype=event_subtype, metadata=metadata)
    except Exception as e:
        print(f"Could not log account event: {e}")


def load_user_emails(user_ids) -> dict[str, str]:
    """{user_id: email} for the Activity Log's "By" column. Service role:
    profiles is readable only by its own user, and the trail must name
    everyone who acted on the company."""
    ids = [i for i in user_ids if i]
    if not ids:
        return {}
    try:
        return {p["id"]: p["email"] for p in get_supabase_admin().table("profiles")
                .select("id, email").in_("id", ids).execute().data or []}
    except Exception as e:
        print(f"Could not load user emails: {e}")
        return {}


def session_user_id() -> str | None:
    """The logged-in user, for audit rows written by functions that are not
    given one. None outside Streamlit (cron scripts)."""
    try:
        user = _st().session_state.get("user")
        return getattr(user, "id", None)
    except Exception:
        return None


# ── Regulatory updates ────────────────────────────────────────

def save_regulatory_update(update: dict) -> str | None:
    """Save a new regulatory update. Returns id if saved, None if duplicate."""
    try:
        supabase = get_supabase_admin()
        if update.get("url"):
            existing = supabase.table("regulatory_updates") \
                .select("id") \
                .eq("url", update["url"]) \
                .execute()
            if existing.data:
                return None
        res = supabase.table("regulatory_updates") \
            .insert(update) \
            .execute()
        return res.data[0]["id"] if res.data else None
    except Exception as e:
        print(f"Could not save regulatory update: {e}")
        return None


def load_recent_regulatory_updates(days: int = 45) -> list[dict]:
    """Updates detected in the last `days` days, any status. Used by the
    monitor's cross-source duplicate check, so rejected items count too:
    an item already reviewed once should not come back via another feed."""
    try:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        return get_supabase_admin().table("regulatory_updates") \
            .select("title, summary, source, published_at, detected_at") \
            .gte("detected_at", since) \
            .execute().data or []
    except Exception as e:
        print(f"Could not load recent regulatory updates: {e}")
        return []


def load_regulatory_updates(status: str | None = None) -> list[dict]:
    """Load regulatory updates, optionally filtered by status."""
    try:
        supabase = get_supabase_admin()
        q = supabase.table("regulatory_updates") \
            .select("*") \
            .order("detected_at", desc=True) \
            .limit(100)
        if status:
            q = q.eq("status", status)
        return q.execute().data or []
    except Exception:
        return []


def approve_regulatory_update(
    update_id: str,
    approved_by: str,
    severity: str = "info",
    send_email: bool = False,
) -> bool:
    """Approve a regulatory update."""
    try:
        supabase = get_supabase_admin()
        supabase.table("regulatory_updates") \
            .update({
                "status": "approved",
                "approved_by": approved_by,
                "approved_at": datetime.now(timezone.utc).isoformat(),
                "severity": severity,
                "send_email": send_email,
            }) \
            .eq("id", update_id) \
            .execute()
        return True
    except Exception as e:
        print(f"Could not approve update: {e}")
        return False


def reject_regulatory_update(update_id: str) -> bool:
    """Reject a regulatory update."""
    try:
        supabase = get_supabase_admin()
        supabase.table("regulatory_updates") \
            .update({"status": "rejected"}) \
            .eq("id", update_id) \
            .execute()
        return True
    except Exception:
        return False


def alert_matches(client: dict, update: dict) -> bool:
    """A regulatory update concerns a client: a regulation in common (or the
    update names none), and the update is EU-wide or names the client's
    country."""
    update_regs = set(update.get("regulations") or [])
    update_countries = set(update.get("countries") or ["EU"])
    reg_match = bool(set(client.get("regulations") or []) & update_regs) or not update_regs
    country_match = "EU" in update_countries or client.get("country", "EU") in update_countries
    return reg_match and country_match


BACKFILL_ALERT_DAYS = 60


def backfill_client_alerts(client: dict, days: int = BACKFILL_ALERT_DAYS) -> int:
    """D-210: a new company gets the matching alerts approved in the last
    `days` days, so its Alerts page isn't empty on day one. Alerts are
    otherwise only created at approval, for the companies that exist then.

    Not emailed: marked email_sent so no later send picks them up, and dated
    when the update was approved, so they sort where they belong."""
    try:
        admin = get_supabase_admin()
        since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        updates = admin.table("regulatory_updates") \
            .select("id, regulations, countries, approved_at") \
            .eq("status", "approved") \
            .gte("approved_at", since) \
            .execute().data or []
        rows = [{"user_id": client["user_id"], "client_id": client["id"], "update_id": u["id"],
                 "email_sent": True, "notified_at": u["approved_at"]}
                for u in updates if alert_matches(client, u)]
        if rows:
            admin.table("client_alerts").insert(rows).execute()
        return len(rows)
    except Exception as e:
        print(f"Could not backfill alerts for the new company: {e}")
        return 0


def create_client_alerts(update_id: str, update: dict) -> int:
    """Create alerts for all clients whose regulations match this update."""
    try:
        supabase = get_supabase_admin()
        clients_res = supabase.table("clients") \
            .select("id, user_id, regulations, country") \
            .execute()
        clients = clients_res.data or []
        blocked = blocked_client_ids()   # D-217: a blocked account gets no alert (nor its email)
        alerts = []
        for client in clients:
            if client["id"] in blocked:
                continue
            if alert_matches(client, update):
                alerts.append({
                    "user_id": client["user_id"],
                    "client_id": client["id"],
                    "update_id": update_id,
                    "email_sent": False,
                })
        if alerts:
            supabase.table("client_alerts").insert(alerts).execute()
        return len(alerts)
    except Exception as e:
        print(f"Could not create client alerts: {e}")
        return 0


def load_client_alerts(user_id: str, unread_only: bool = False) -> list[dict]:
    """Load alerts for a client user.

    Not filtered by user_id (S38) — RLS's has_client_access(client_id,
    user_id) already restricts this to alerts for clients the current
    account owns or is a workspace member of, which is a superset of the
    old owned-only behaviour for an owner and correctly widens it for a
    member. The user_id parameter is unused by the query now; kept so
    every call site's signature stays unchanged.
    """
    try:
        supabase = get_supabase()
        q = supabase.table("client_alerts") \
            .select("*, regulatory_updates(*)") \
            .order("notified_at", desc=True) \
            .limit(50)
        if unread_only:
            q = q.is_("read_at", "null")
        return q.execute().data or []
    except Exception:
        return []


def mark_alert_read(alert_id: str, user_id: str) -> bool:
    """Mark an alert as read. Filtered on id alone (S38) — see
    load_client_alerts's note."""
    try:
        supabase = get_supabase()
        supabase.table("client_alerts") \
            .update({"read_at": datetime.now(timezone.utc).isoformat()}) \
            .eq("id", alert_id) \
            .execute()
        return True
    except Exception:
        return False


def mark_all_alerts_read(user_id: str) -> bool:
    """Mark every unread alert read in one update (usability audit H8). RLS
    scopes it to the clients this account can see, as for the reads."""
    try:
        get_supabase().table("client_alerts") \
            .update({"read_at": datetime.now(timezone.utc).isoformat()}) \
            .is_("read_at", "null") \
            .execute()
        return True
    except Exception:
        return False


def count_unread_alerts(user_id: str) -> int:
    """Count unread alerts for a user. Not filtered by user_id (S38) —
    see load_client_alerts's note."""
    try:
        supabase = get_supabase()
        res = supabase.table("client_alerts") \
            .select("id", count="exact") \
            .is_("read_at", "null") \
            .execute()
        return res.count or 0
    except Exception:
        return 0


# ── Qdrant ingestion ──────────────────────────────────────────────────────────

def _fetch_article_text(url: str, timeout: int = 10, _follow_translation: bool = True) -> str | None:
    """Fetch full article text from URL. Returns None if blocked or failed."""
    try:
        import requests
        from urllib.parse import urljoin
        from bs4 import BeautifulSoup
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }
        resp = requests.get(url, headers=headers, timeout=timeout)
        if resp.status_code != 200 or len(resp.text) < 500:
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        # The Belgian DPA serves an English stub ("The requested content is
        # not available in English") linking to the FR/NL pages that hold
        # the real text. Follow one hop, French first.
        if _follow_translation and "not available in English" in soup.get_text(" "):
            links = soup.select("a[href]")
            for lang in ("Français", "Nederlands"):
                for a in links:
                    if lang in a.get_text():
                        text = _fetch_article_text(urljoin(resp.url, a["href"]), timeout,
                                                   _follow_translation=False)
                        if text:
                            return text
        for tag in soup(["nav", "footer", "script", "style", "header", "aside"]):
            tag.decompose()
        for selector in ["article", "main", ".content", "#content", ".document-content"]:
            el = soup.select_one(selector)
            if el:
                text = el.get_text(separator="\n", strip=True)
                if len(text) > 300:
                    return text
        text = soup.get_text(separator="\n", strip=True)
        return text if len(text) > 300 else None
    except Exception as e:
        print(f"Could not fetch article text from {url}: {e}")
        return None


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping word-count chunks."""
    words = text.split()
    if not words:
        return []
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        if chunk.strip():
            chunks.append(chunk.strip())
        if end >= len(words):
            break
        start += chunk_size - overlap
    return chunks


def _embed_texts(texts: list[str]) -> list[list[float]] | None:
    """Embed texts using Mistral mistral-embed."""
    try:
        import requests as req
        api_key = os.environ["MISTRAL_API_KEY"]
        resp = req.post(
            "https://api.mistral.ai/v1/embeddings",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={"model": "mistral-embed", "input": texts},
            timeout=30,
        )
        resp.raise_for_status()
        rdata = resp.json()
        _usage = rdata.get("usage", {})
        try:
            log_token_usage(
                user_id=SYSTEM_USER_ID,
                feature="embedding",
                client_id=None,
                input_tokens=_usage.get("prompt_tokens", 0),
                output_tokens=0,
                model="mistral-embed",
            )
        except Exception:
            pass
        return [item["embedding"] for item in rdata["data"]]
    except Exception as e:
        print(f"Embedding failed: {e}")
        return None


def _upsert_to_qdrant(points: list[dict]) -> tuple[bool, str | None]:
    """Upsert points into Qdrant collection."""
    try:
        import requests as req
        qdrant_url = os.environ["QDRANT_URL"]
        qdrant_key = os.environ["QDRANT_API_KEY"]
        collection = os.environ.get("QDRANT_COLLECTION", "regulations")
        resp = req.put(
            f"{qdrant_url}/collections/{collection}/points",
            headers={"api-key": qdrant_key, "Content-Type": "application/json"},
            json={"points": points},
            timeout=30,
        )
        if not resp.ok:
            error_msg = f"HTTP {resp.status_code}: {resp.text[:300]}"
            print(f"Qdrant upsert failed: {error_msg}")
            return False, error_msg
        return True, None
    except Exception as e:
        msg = str(e)
        print(f"Qdrant upsert exception: {msg}")
        return False, msg


def ingest_alert_to_qdrant(update: dict) -> dict:
    """Ingest an approved regulatory alert into Qdrant."""
    result = {
        "success": False,
        "summary_ingested": False,
        "full_text_ingested": False,
        "chunks_ingested": 0,
        "error": None,
    }
    update_id = update.get("id", str(uuid.uuid4()))
    summary   = (update.get("summary") or "").strip()
    url       = update.get("url") or ""
    source    = update.get("source") or ""
    title     = update.get("title") or "Regulatory Update"
    detected  = update.get("detected_at") or datetime.now(timezone.utc).isoformat()
    regulations = update.get("regulations") or []
    countries   = update.get("countries") or ["EU"]
    regulation  = regulations[0] if regulations else "general"
    country     = countries[0] if countries else "EU"
    reg_map = {"gdpr": "GDPR", "nis2": "NIS2", "eu_ai_act": "EU_AI_ACT", "general": "general"}
    regulation_norm = reg_map.get(regulation.lower(), regulation.upper())
    if not summary:
        result["error"] = "No summary — cannot ingest"
        return result
    points = []
    emb = _embed_texts([summary])
    if not emb:
        result["error"] = "Embedding failed for summary"
        return result
    points.append({
        "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{update_id}:summary")),
        "vector": emb[0],
        "payload": {
            "text": summary, "source": source, "url": url, "title": title,
            "language": "en", "country": country, "doc_type": "supplementary",
            "parent_regulation": regulation_norm, "type": "regulatory_update",
            "alert_id": update_id, "detected_at": detected, "chunk_type": "summary",
        },
    })
    result["summary_ingested"] = True
    if url:
        article_text = _fetch_article_text(url)
        if article_text:
            chunks = _chunk_text(article_text, chunk_size=500, overlap=50)
            all_embeddings = []
            for i in range(0, len(chunks), 10):
                batch_emb = _embed_texts(chunks[i:i+10])
                if batch_emb:
                    all_embeddings.extend(batch_emb)
                else:
                    break
            for idx, (chunk, vector) in enumerate(zip(chunks, all_embeddings)):
                points.append({
                    "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{update_id}:chunk:{idx}")),
                    "vector": vector,
                    "payload": {
                        "text": chunk, "source": source, "url": url, "title": title,
                        "language": "en", "country": country, "doc_type": "supplementary",
                        "parent_regulation": regulation_norm, "type": "regulatory_update",
                        "alert_id": update_id, "detected_at": detected,
                        "chunk_type": "full_text", "chunk_index": idx,
                    },
                })
            result["full_text_ingested"] = len(all_embeddings) > 0
    if points:
        ok, err = _upsert_to_qdrant(points)
        if ok:
            result["success"] = True
            result["chunks_ingested"] = len(points)
        else:
            result["error"] = err or "Qdrant upsert failed"
    else:
        result["error"] = "No points to upsert"
    return result


def mark_alert_ingested(update_id: str, chunks_count: int) -> bool:
    """Mark a regulatory update as ingested into Qdrant."""
    try:
        supabase = get_supabase_admin()
        supabase.table("regulatory_updates") \
            .update({
                "kb_ingested": True,
                "kb_ingested_at": datetime.now(timezone.utc).isoformat(),
                "kb_chunks_count": chunks_count,
            }) \
            .eq("id", update_id) \
            .execute()
        return True
    except Exception as e:
        print(f"Could not mark alert as ingested: {e}")
        return False


# ── Token usage logging ───────────────────────────────────────────────────────

_MISTRAL_INPUT_COST_PER_M  = 2.00
_MISTRAL_OUTPUT_COST_PER_M = 6.00
# USD per million tokens (input, output), by model. An estimate for the
# dashboard, not an invoice: check against Mistral's price list when it
# changes. Unknown models are priced as Large.
_MISTRAL_PRICES = {
    "mistral-large-latest": (_MISTRAL_INPUT_COST_PER_M, _MISTRAL_OUTPUT_COST_PER_M),
    "mistral-small-latest": (0.10, 0.30),
    "mistral-embed":        (0.10, 0.0),
}


def log_mistral_usage(response_json: dict | None, feature: str,
                      user_id: str | None = None, client_id: str | None = None,
                      model: str = "mistral-large-latest") -> None:
    """Log the `usage` block of a Mistral answer. Never raises: a logging
    failure must not cost the caller its result."""
    try:
        u = (response_json or {}).get("usage") or {}
        log_token_usage(user_id, feature,
                        int(u.get("prompt_tokens") or 0),
                        int(u.get("completion_tokens") or 0),
                        client_id=client_id, model=model)
    except Exception as e:
        print(f"Could not log token usage: {e}")


def log_token_usage(
    user_id: str | None,
    feature: str,
    input_tokens: int,
    output_tokens: int,
    client_id: str | None = None,
    model: str = "mistral-large-latest",
) -> bool:
    """Log a Mistral API call's token usage to usage_logs.
    Pass user_id=SYSTEM_USER_ID for monitoring/cron calls.
    Pass user_id=None for truly anonymous calls (inserts without user_id).
    """
    try:
        total = input_tokens + output_tokens
        if total == 0:
            return True
        p_in, p_out = _MISTRAL_PRICES.get(model, _MISTRAL_PRICES["mistral-large-latest"])
        cost = (input_tokens / 1_000_000) * p_in + (output_tokens / 1_000_000) * p_out
        row = {
            "feature":       feature,
            "model":         model,
            "input_tokens":  input_tokens,
            "output_tokens": output_tokens,
            "total_tokens":  total,
            "cost_usd":      round(cost, 6),
        }
        # Only a real account goes in user_id (a foreign key to auth.users).
        # SYSTEM_USER_ID, the monitoring jobs' sentinel, is no account: until
        # 9 Nov every monitoring and embedding row was refused for it and the
        # error only printed, so the dashboard showed no internal usage.
        if user_id and user_id not in ("system", SYSTEM_USER_ID):
            row["user_id"] = user_id
        if client_id:
            row["client_id"] = client_id
        supabase = get_supabase_admin()
        supabase.table("usage_logs").insert(row).execute()
        return True
    except Exception as e:
        print(f"Could not log token usage: {e}")
        return False


def load_token_usage(
    since: str | None = None,
    user_id: str | None = None,
) -> list[dict]:
    """Load usage_logs, optionally filtered by date and/or user."""
    try:
        supabase = get_supabase_admin()
        q = supabase.table("usage_logs") \
            .select("*") \
            .order("created_at", desc=True) \
            .limit(5000)
        if since:
            q = q.gte("created_at", since)
        if user_id:
            q = q.eq("user_id", user_id)
        return q.execute().data or []
    except Exception as e:
        print(f"Could not load token usage: {e}")
        return []


def get_token_summary_by_client(since: str | None = None) -> list[dict]:
    """Aggregate token usage per client."""
    try:
        rows = load_token_usage(since=since)
        summary: dict[str, dict] = {}
        for row in rows:
            key = row.get("client_id") or row.get("user_id", "unknown")
            if key not in summary:
                summary[key] = {
                    "user_id":        row.get("user_id"),
                    "client_id":      row.get("client_id"),
                    "total_tokens":   0,
                    "total_cost_usd": 0.0,
                    "call_count":     0,
                    "by_feature":     {},
                }
            s = summary[key]
            s["total_tokens"]   += row.get("total_tokens", 0)
            s["total_cost_usd"] += float(row.get("cost_usd", 0))
            s["call_count"]     += 1
            feat = row.get("feature", "unknown")
            s["by_feature"][feat] = s["by_feature"].get(feat, 0) + row.get("total_tokens", 0)
        return list(summary.values())
    except Exception as e:
        print(f"Could not compute token summary: {e}")
        return []

# ── S21: Audit trail ──────────────────────────────────────────────────────────

def log_audit_event(
    company_id: str,
    event_type: str,
    summary: str,
    user_id: str | None = None,
    event_subtype: str | None = None,
    resource_id: str | None = None,
    metadata: dict | None = None,
) -> bool:
    """Write a row to audit_log. Uses service role to bypass RLS on insert,
    since audit_log intentionally has no insert policy for anon/authenticated."""
    try:
        supabase = get_supabase_admin()
        supabase.table("audit_log").insert({
            "company_id": company_id,
            "user_id": user_id,
            "event_type": event_type,
            "event_subtype": event_subtype,
            "resource_id": resource_id,
            "summary": summary,
            "metadata": metadata or {},
        }).execute()
        return True
    except Exception as e:
        print(f"Could not log audit event: {e}")
        return False


# ── S22: Answer feedback ──────────────────────────────────────────────────────

# Beta collects rating + reason codes + comment. Commercial collects rating
# only (plus a separate general suggestion form). One table, two UI depths —
# switched by FEEDBACK_MODE, same pattern as the annual-billing toggle.
FEEDBACK_MODE = os.environ.get("FEEDBACK_MODE", "beta")  # "beta" | "standard"

FEEDBACK_REASONS = [
    ("inaccurate",     "Factually wrong"),
    ("outdated",       "Out of date"),
    ("wrong_reg",      "Cited the wrong regulation"),
    ("incomplete",     "Incomplete answer"),
    ("not_grounded",   "Not supported by the sources"),
    ("unclear",        "Hard to understand"),
    ("wrong_language", "Wrong language"),
]


def save_answer_feedback(
    user_id: str,
    rating: str,
    client_id: str | None = None,
    session_id: str | None = None,
    message_id: str | None = None,
    reason_codes: list[str] | None = None,
    comment: str | None = None,
    question: str | None = None,
    answer: str | None = None,
    sources: list[dict] | None = None,
) -> bool:
    """Record feedback on a single answer.

    question/answer/sources are snapshotted rather than referenced: clients
    can delete conversations, and the quality signal must outlive that.
    Upserts on (message_id, user_id) so changing a rating replaces it.
    """
    try:
        supabase = get_supabase()
        payload = {
            "user_id":      user_id,
            "client_id":    client_id,
            "session_id":   session_id,
            "message_id":   message_id,
            "rating":       rating,
            "reason_codes": reason_codes or [],
            "comment":      (comment or "").strip() or None,
            "question":     question,
            "answer":       answer,
            "sources":      sources or [],
        }
        if message_id:
            supabase.table("answer_feedback") \
                .upsert(payload, on_conflict="message_id,user_id") \
                .execute()
        else:
            supabase.table("answer_feedback").insert(payload).execute()
        return True
    except Exception as e:
        _st().error(f"Could not save feedback: {e}")
        return False


def load_feedback_for_session(user_id: str, session_id: str) -> dict[str, dict]:
    """Existing feedback for a conversation, keyed by message_id.

    Used to re-render thumbs state when a conversation is reloaded.
    Filtered on session_id alone (S38) — see load_client_alerts's note.
    """
    try:
        supabase = get_supabase()
        res = supabase.table("answer_feedback") \
            .select("message_id, rating, reason_codes, comment") \
            .eq("session_id", session_id) \
            .execute()
        return {r["message_id"]: r for r in (res.data or []) if r.get("message_id")}
    except Exception:
        return {}


def load_all_feedback(rating: str | None = None, limit: int = 200) -> list[dict]:
    """Admin: feedback across all clients, newest first."""
    try:
        supabase = get_supabase()
        query = supabase.table("answer_feedback").select("*")
        if rating:
            query = query.eq("rating", rating)
        res = query.order("created_at", desc=True).limit(limit).execute()
        return res.data or []
    except Exception as e:
        _st().error(f"Could not load feedback: {e}")
        return []


def get_feedback_summary() -> dict:
    """Admin: aggregate counts for the feedback dashboard.

    Aggregated in Python for the same reason as load_chat_sessions —
    PostgREST has no GROUP BY. Move to an RPC if volume grows.
    """
    try:
        supabase = get_supabase()
        res = supabase.table("answer_feedback") \
            .select("rating, reason_codes, created_at") \
            .execute()
        rows = res.data or []
        up = sum(1 for r in rows if r.get("rating") == "up")
        down = sum(1 for r in rows if r.get("rating") == "down")
        reasons: dict[str, int] = {}
        for r in rows:
            for code in (r.get("reason_codes") or []):
                reasons[code] = reasons.get(code, 0) + 1
        total = up + down
        return {
            "total":         total,
            "up":            up,
            "down":          down,
            "positive_rate": round(100 * up / total, 1) if total else None,
            "reasons":       dict(sorted(reasons.items(),
                                         key=lambda kv: kv[1], reverse=True)),
        }
    except Exception:
        return {"total": 0, "up": 0, "down": 0, "positive_rate": None, "reasons": {}}


# ── S22: Support ticketing ────────────────────────────────────────────────────

TICKET_CATEGORIES = [
    ("bug",               "Something's broken"),
    ("question",          "How do I…"),
    ("feature_request",   "Suggestion / feature request"),
    ("compliance_answer", "A compliance answer was wrong or outdated"),
    ("billing",           "Billing & account"),
    ("data_request",      "Data & privacy request"),
]

TICKET_SEVERITIES = [
    ("critical", "Critical — platform unusable, or compliance data at risk"),
    ("high",     "High — a core feature is blocked, workaround is painful"),
    ("normal",   "Normal — degraded but workable"),
    ("low",      "Low — cosmetic, or a question"),
]

TICKET_STATUSES = [
    "open", "in_progress", "waiting_on_client", "resolved", "closed",
]

TICKET_PRIORITIES = ["urgent", "high", "normal", "low"]


def create_ticket(
    user_id: str,
    subject: str,
    body: str,
    category: str = "question",
    context: str = "other",
    context_ref: str | None = None,
    reported_severity: str = "normal",
    client_id: str | None = None,
) -> str | None:
    """Create a thread, a ticket pointing at it, and the opening message.

    Returns the ticket id. Not transactional across the three inserts —
    PostgREST has no multi-statement transaction — so the thread is created
    first and orphaned only if a later step fails, which is recoverable.

    severity is seeded from reported_severity; admin can override it later
    while reported_severity keeps what the client originally claimed.
    """
    try:
        supabase = get_supabase()

        # The id is made here and the row is not read back (S49): a client
        # may only SELECT a thread once a ticket of theirs points at it
        # (message_threads_select), so the insert's default read-back was
        # refused with 42501 for every non-admin. The one admin account
        # passes is_admin_user(), which is how this went unnoticed.
        from postgrest import ReturnMethod
        thread_id = str(uuid.uuid4())
        supabase.table("message_threads").insert({
            "id": thread_id,
            "thread_type": "ticket",
        }, returning=ReturnMethod.minimal).execute()

        ticket_res = supabase.table("support_tickets").insert({
            "user_id":           user_id,
            "client_id":         client_id,
            "thread_id":         thread_id,
            "subject":           subject.strip()[:200],
            "category":          category,
            "context":           context,
            "context_ref":       context_ref,
            "reported_severity": reported_severity,
            "severity":          reported_severity,
            "status":            "open",
        }).execute()
        ticket_rows = ticket_res.data or []
        if not ticket_rows:
            _st().error("Could not create the ticket.")
            return None
        ticket_id = ticket_rows[0]["id"]

        post_thread_message(thread_id, user_id, "client", body)

        log_audit_event(
            company_id=client_id,
            user_id=user_id,
            event_type="support_ticket_created",
            event_subtype=category,
            resource_id=ticket_id,
            summary=f"Opened support ticket: {subject.strip()[:80]}",
            metadata={"context": context, "reported_severity": reported_severity},
        )
        return ticket_id
    except Exception as e:
        _st().error(f"Could not create ticket: {e}")
        return None


def post_thread_message(thread_id: str, author_id: str | None,
                        author_role: str, body: str) -> str | None:
    """Add a message to a thread. Returns the new message id."""
    try:
        supabase = get_supabase()
        res = supabase.table("messages").insert({
            "thread_id":   thread_id,
            "author_id":   author_id,
            "author_role": author_role,
            "body":        body.strip(),
        }).execute()
        rows = res.data or []
        return rows[0].get("id") if rows else None
    except Exception as e:
        _st().error(f"Could not post message: {e}")
        return None


def load_thread_messages(thread_id: str) -> list[dict]:
    """All messages in a thread, oldest first."""
    try:
        supabase = get_supabase()
        res = supabase.table("messages") \
            .select("*") \
            .eq("thread_id", thread_id) \
            .order("created_at") \
            .execute()
        return res.data or []
    except Exception as e:
        _st().error(f"Could not load conversation: {e}")
        return []


def load_my_tickets(user_id: str) -> list[dict]:
    """Client-facing: tickets for clients this account can access, newest
    activity first. Not filtered by user_id (S38) — see
    load_client_alerts's note; a ticket with no client_id still falls
    back to the filer alone, via RLS's NULL-client_id branch."""
    try:
        supabase = get_supabase()
        res = supabase.table("support_tickets") \
            .select("*") \
            .order("updated_at", desc=True) \
            .execute()
        return res.data or []
    except Exception as e:
        _st().error(f"Could not load your requests: {e}")
        return []


def load_all_tickets(status: str | None = None,
                     category: str | None = None,
                     limit: int = 200) -> list[dict]:
    """Admin: all tickets, optionally filtered."""
    try:
        supabase = get_supabase()
        query = supabase.table("support_tickets").select("*")
        if status:
            query = query.eq("status", status)
        if category:
            query = query.eq("category", category)
        res = query.order("updated_at", desc=True).limit(limit).execute()
        return res.data or []
    except Exception as e:
        _st().error(f"Could not load tickets: {e}")
        return []


def get_ticket(ticket_id: str) -> dict | None:
    """Load a single ticket. RLS decides whether the caller may see it."""
    try:
        supabase = get_supabase()
        res = supabase.table("support_tickets") \
            .select("*") \
            .eq("id", ticket_id) \
            .limit(1) \
            .execute()
        rows = res.data or []
        return rows[0] if rows else None
    except Exception as e:
        _st().error(f"Could not load ticket: {e}")
        return None


def update_ticket(ticket_id: str, updates: dict,
                  actor_id: str | None = None) -> bool:
    """Update ticket fields (status, severity, priority, assignment).

    Status transitions are written to the S21 audit trail — the same
    infrastructure S40 will use for document workflow transitions.
    """
    try:
        supabase = get_supabase()
        payload = dict(updates)
        payload["updated_at"] = datetime.now(timezone.utc).isoformat()
        if payload.get("status") in ("resolved", "closed"):
            payload.setdefault("resolved_at",
                               datetime.now(timezone.utc).isoformat())

        supabase.table("support_tickets") \
            .update(payload) \
            .eq("id", ticket_id) \
            .execute()

        if "status" in updates:
            ticket = get_ticket(ticket_id)
            log_audit_event(
                company_id=(ticket or {}).get("client_id"),
                user_id=actor_id,
                event_type="support_ticket_status_changed",
                event_subtype=updates["status"],
                resource_id=ticket_id,
                summary=f"Ticket moved to {updates['status'].replace('_', ' ')}",
                metadata={k: v for k, v in updates.items() if k != "status"},
            )
        return True
    except Exception as e:
        _st().error(f"Could not update ticket: {e}")
        return False


def mark_thread_read(thread_id: str, reader_role: str) -> bool:
    """Mark messages from the other party as read.

    reader_role is who is doing the reading, so a client marks admin
    messages read and vice versa.
    """
    try:
        other = "admin" if reader_role == "client" else "client"
        supabase = get_supabase()
        supabase.table("messages") \
            .update({"read_at": datetime.now(timezone.utc).isoformat()}) \
            .eq("thread_id", thread_id) \
            .eq("author_role", other) \
            .is_("read_at", "null") \
            .execute()
        return True
    except Exception:
        return False


def count_unread_replies(user_id: str) -> int:
    """Client-facing badge: unread admin replies across accessible tickets.
    Not filtered by user_id (S38) — see load_my_tickets's note."""
    try:
        supabase = get_supabase()
        tickets = supabase.table("support_tickets") \
            .select("thread_id") \
            .not_.in_("status", ["closed"]) \
            .execute()
        thread_ids = [t["thread_id"] for t in (tickets.data or [])]
        if not thread_ids:
            return 0
        res = supabase.table("messages") \
            .select("id", count="exact") \
            .in_("thread_id", thread_ids) \
            .eq("author_role", "admin") \
            .is_("read_at", "null") \
            .execute()
        return res.count or 0
    except Exception:
        return 0


def count_open_tickets() -> int:
    """Admin nav badge: tickets needing attention.

    Uses a count-only query rather than fetching rows — this runs on every
    admin page load.
    """
    try:
        supabase = get_supabase()
        res = supabase.table("support_tickets") \
            .select("id", count="exact") \
            .in_("status", ["open", "in_progress"]) \
            .execute()
        return res.count or 0
    except Exception:
        return 0


def get_ticket_owner_email(ticket_id: str) -> str | None:
    """Email of the client who owns a ticket, for reply notifications.

    Service role: an admin replying needs to read another user's profile
    row, which the session client cannot do under RLS.
    """
    try:
        supabase = get_supabase_admin()
        t = supabase.table("support_tickets") \
            .select("user_id") \
            .eq("id", ticket_id) \
            .limit(1) \
            .execute()
        rows = t.data or []
        if not rows or not rows[0].get("user_id"):
            return None

        p = supabase.table("profiles") \
            .select("email") \
            .eq("id", rows[0]["user_id"]) \
            .limit(1) \
            .execute()
        prows = p.data or []
        return (prows[0].get("email") if prows else None) or None
    except Exception as e:
        print(f"Could not resolve ticket owner email: {e}")
        return None


def thread_has_unread_admin_message(thread_id: str) -> bool:
    """True if an earlier admin reply in this thread is still unread.

    Used to throttle notifications to the 0 -> 1 unread transition: posting
    three replies in a row while working a ticket should produce one nudge,
    not three. Read state lives per-message on messages.read_at, and
    mark_thread_read('client') clears it when the client opens the thread —
    so the next reply after they read is a fresh 0 -> 1 and does notify.
    """
    try:
        supabase = get_supabase_admin()
        res = supabase.table("messages") \
            .select("id", count="exact") \
            .eq("thread_id", thread_id) \
            .eq("author_role", "admin") \
            .is_("read_at", "null") \
            .execute()
        return (res.count or 0) > 0
    except Exception as e:
        print(f"Could not check unread admin messages: {e}")
        return True  # fail closed: skip the email rather than risk a burst


# ── S17: Monitoring sources (dynamic, from DB) ────────────────────────────────

def load_monitoring_sources(monitor_type: str | None = None) -> list[dict]:
    """
    Load active monitoring sources from the monitoring_sources table.
    monitor_type: 'regulatory' | 'marketing' | None (all)
    Returns list of source dicts ready for use in monitor scripts.
    """
    try:
        supabase = get_supabase_admin()
        q = supabase.table("monitoring_sources") \
            .select("*") \
            .eq("active", True) \
            .order("name")
        if monitor_type:
            q = q.eq("monitor_type", monitor_type)
        return q.execute().data or []
    except Exception as e:
        print(f"Could not load monitoring sources: {e}")
        return []


def save_monitoring_source(source: dict) -> str | None:
    """Create a new monitoring source. Returns id on success."""
    try:
        supabase = get_supabase_admin()
        res = supabase.table("monitoring_sources").insert({
            "name":             source["name"],
            "url":              source.get("url"),
            "fetch_type":       source.get("fetch_type", "rss"),
            "monitor_type":     source.get("monitor_type", "regulatory"),
            "category":         source.get("category", ""),
            "query":            source.get("query"),
            "regulations":      source.get("regulations", []),
            "countries":        source.get("countries", []),
            "filter_keywords":  source.get("filter_keywords", []),
            "active":           source.get("active", True),
        }).execute()
        return res.data[0]["id"] if res.data else None
    except Exception as e:
        print(f"Could not save monitoring source: {e}")
        return None


def update_monitoring_source(source_id: str, updates: dict) -> bool:
    """Update a monitoring source."""
    try:
        supabase = get_supabase_admin()
        supabase.table("monitoring_sources") \
            .update(updates) \
            .eq("id", source_id) \
            .execute()
        return True
    except Exception as e:
        print(f"Could not update monitoring source: {e}")
        return False


def delete_monitoring_source(source_id: str) -> bool:
    """Delete a monitoring source."""
    try:
        supabase = get_supabase_admin()
        supabase.table("monitoring_sources") \
            .delete() \
            .eq("id", source_id) \
            .execute()
        return True
    except Exception as e:
        print(f"Could not delete monitoring source: {e}")
        return False


# ── S17: Marketing updates ────────────────────────────────────────────────────

def save_marketing_update(update: dict) -> str | None:
    """Save a new marketing update. Returns id if saved, None if duplicate."""
    try:
        supabase = get_supabase_admin()
        # Deduplication handled by url_hash unique constraint in DB
        res = supabase.table("marketing_updates") \
            .insert(update) \
            .execute()
        return res.data[0]["id"] if res.data else None
    except Exception as e:
        err_str = str(e)
        if "unique" in err_str.lower() or "duplicate" in err_str.lower():
            return None  # Duplicate — silently skip
        print(f"Could not save marketing update: {e}")
        return None


def load_marketing_updates(status: str | None = None,
                            category: str | None = None) -> list[dict]:
    """Load marketing updates, optionally filtered by status and/or category."""
    try:
        supabase = get_supabase_admin()
        q = supabase.table("marketing_updates") \
            .select("*") \
            .order("created_at", desc=True) \
            .limit(100)
        if status:
            q = q.eq("status", status)
        if category:
            q = q.eq("category", category)
        return q.execute().data or []
    except Exception:
        return []


def approve_marketing_update(update_id: str, publish_to_pulse: bool = False) -> bool:
    """Approve a marketing update, optionally publishing to Compliance Pulse."""
    try:
        supabase = get_supabase_admin()
        supabase.table("marketing_updates") \
            .update({
                "status": "approved",
                "published_to_pulse": publish_to_pulse,
            }) \
            .eq("id", update_id) \
            .execute()
        return True
    except Exception as e:
        print(f"Could not approve marketing update: {e}")
        return False


def reject_marketing_update(update_id: str) -> bool:
    """Reject a marketing update."""
    try:
        supabase = get_supabase_admin()
        supabase.table("marketing_updates") \
            .update({"status": "rejected"}) \
            .eq("id", update_id) \
            .execute()
        return True
    except Exception:
        return False


def save_linkedin_draft(update_id: str, draft: str,
                         table: str = "marketing_updates") -> bool:
    """Save a LinkedIn draft to a marketing or regulatory update."""
    try:
        supabase = get_supabase_admin()
        supabase.table(table) \
            .update({"linkedin_draft": draft}) \
            .eq("id", update_id) \
            .execute()
        return True
    except Exception as e:
        print(f"Could not save LinkedIn draft: {e}")
        return False


# ── S17: Monitor runs ─────────────────────────────────────────────────────────

def start_monitor_run(monitor_type: str, triggered_by: str = "manual") -> str | None:
    """Log the start of a monitoring run.
    Returns run_id to pass to complete_monitor_run().
    """
    try:
        supabase = get_supabase_admin()
        res = supabase.table("monitor_runs").insert({
            "monitor_type": monitor_type,
            "triggered_by": triggered_by,
            "status":       "running",
        }).execute()
        return res.data[0]["id"] if res.data else None
    except Exception as e:
        print(f"Could not start monitor run: {e}")
        return None


def complete_monitor_run(
    run_id: str,
    total_fetched: int,
    total_saved: int,
    total_skipped: int,
    total_errors: int,
    source_stats: list,
    token_usage: dict,
    status: str = "completed",
    error_message: str | None = None,
) -> bool:
    """Log the completion of a monitoring run."""
    try:
        supabase = get_supabase_admin()
        completed_at = datetime.now(timezone.utc).isoformat()

        # Compute duration by fetching started_at
        run = supabase.table("monitor_runs") \
            .select("started_at") \
            .eq("id", run_id) \
            .single() \
            .execute()
        duration = None
        if run.data:
            started = datetime.fromisoformat(run.data["started_at"])
            completed = datetime.fromisoformat(completed_at)
            duration = int((completed - started).total_seconds())

        supabase.table("monitor_runs").update({
            "completed_at":    completed_at,
            "duration_seconds": duration,
            "total_fetched":   total_fetched,
            "total_saved":     total_saved,
            "total_skipped":   total_skipped,
            "total_errors":    total_errors,
            "source_stats":    source_stats,
            "token_usage":     token_usage,
            "status":          status,
            "error_message":   error_message,
        }).eq("id", run_id).execute()
        return True
    except Exception as e:
        print(f"Could not complete monitor run: {e}")
        return False


def load_monitor_runs(monitor_type: str | None = None, limit: int = 20) -> list[dict]:
    """Load recent monitor runs for admin BO display."""
    try:
        supabase = get_supabase_admin()
        q = supabase.table("monitor_runs") \
            .select("*") \
            .order("started_at", desc=True) \
            .limit(limit)
        if monitor_type:
            q = q.eq("monitor_type", monitor_type)
        return q.execute().data or []
    except Exception:
        return []



def set_user_language(user_id: str, language: str, by: str | None = None) -> bool:
    """Back office (S64, D-167): a person's language — their interface and
    the language RECOSA writes to them in."""
    try:
        get_supabase_admin().table("profiles").update({"ui_language": language})             .eq("id", user_id).execute()
        return True
    except Exception as e:
        print(f"Could not set the language: {e}")
        return False
