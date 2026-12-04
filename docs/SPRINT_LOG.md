# RECOSA — Sprint Log and Decision Register

**Maintained by:** Fabrice Fonder
**Last updated:** 18 September 2026 (S33 closed)
**Purpose:** the standing record of what was built, why, and what was decided against.

> **This file was not in version control until 4 September 2026.** It was
> maintained as a local copy, and D-12 through D-42 were lost as a result —
> written during the S25, S26 and S26A sessions and never committed. Two
> surviving working documents allowed D-42, D-43 and D-44 to be recovered; the
> rest are gone, and the gap is recorded in section 4 rather than papered over.
>
> **Commit this file.** An uncommitted decision register is the same failure it
> exists to prevent.

---

## How to use this document

This exists because reasoning agreed in conversation and written nowhere gets
reversed by accident six months later. Three rules keep it useful:

1. **Append at sprint close, not at sprint start.** Scope changes during a
   sprint; recording the plan produces a document that disagrees with the code.
2. **Record the decision and the rejected alternative.** "We use Postgres for
   reference data" is worth little. "We use Postgres rather than a Python
   constant *because* the S43 scanner needs to query it" is what stops a future
   reader undoing it.
3. **Decisions live in section 4, not in the sprint entries.** Sprints are
   chronological and get stale; decisions are current until superseded.

### Confidence in this record

| Sprints | Source | Reliability |
|---|---|---|
| S25–S27 | Written same-session | High — decisions recorded with their rejected alternatives |
| S20–S24 | Detailed working notes | High — file names, error codes, specific fixes |
| S12–S19 | Session summaries | Good — objectives and key decisions, fewer specifics |
| S1–S11 | Early session summaries | Partial — objectives reliable, implementation detail thin |

S11 in particular is uncertain: the roadmap at the time listed it as data
extraction from uploaded documents to pre-fill generation, but that feature was
explicitly deferred in the same discussion. **Worth confirming against the
repository before relying on it.**

### Before deleting old conversations

The assistant's memory of this project is *derived from* those conversations.
Deleting them eventually removes the derived entries too. So: verify this
document is complete first, delete second. Anything not written here is lost.

---

## 1. What RECOSA is

An EU-native regulatory compliance platform for SMEs in Belgium and France,
covering GDPR, NIS2, ePrivacy and the EU AI Act. It delivers AI-powered Q&A
grounded in regulatory text, document generation, gap assessment, website
auditing, and regulatory monitoring.

Solo-founded, bootstrapped, pre-beta. The beta gate is **S33** (GDPR data
deletion + session security hardening).

**Positioning:** the intersection of three regulations converging on SMEs at
once — a gap no existing tool addressed at the time of the original analysis.

**Domains:** recosa.eu (primary, marketing site), recosa.ai (registered).
Contact: hello@recosa.ai.

### Stack

| Layer | Choice | Note |
|---|---|---|
| Client app | Streamlit on Streamlit Cloud | `app.py` + `pages/` |
| Admin back-office | Streamlit, same repo | `admin_app.py` + `pages_admin/` |
| Database | Supabase (Postgres, PostgREST, Auth, Storage, Edge Functions) | |
| Vector store | Qdrant Cloud, eu-central-1 AWS | collection `regulations` |
| LLM | Mistral via **raw REST** | `mistral-embed`, `mistral-large-latest`; no SDK in repo |
| Email | Brevo | transactional, content-free only |
| Marketing site | Framer | |
| Cron | GitHub Actions | monitoring jobs |
| Analytics | Umami | Google Analytics rejected — inconsistent with EU-sovereign positioning |

**EU sovereignty is a product constraint, not a preference.** No CLOUD Act
exposure anywhere in the stack. It is the differentiator against US-hosted
competitors and it constrains vendor choice throughout.

---

## 2. Sprint log

### Phase 1 — Foundation (S1–S9)

**S1 — Semantic embeddings.** Replaced the TF-IDF prototype with
`mistral-embed`. Called over raw HTTP because the `mistralai` library failed to
import in the original environment; that workaround became permanent and there
is still no Mistral SDK in the repo.

**S2 — Persistent vector storage.** Qdrant Cloud, with payload indexes on
`language`, `country`, `doc_type` and `parent_regulation`.

**S3 — Regulatory ingestion.** GDPR, NIS2 and the EU AI Act in EN/FR/NL.
EUR-Lex blocks automated fetching (HTTP 202 with empty body) from both
Streamlit Cloud and Colab IP ranges, so **PDFs must be downloaded manually and
uploaded to Colab**. This is still true and still the ingestion path.

**S4 — Admin upload interface.** Add/edit/delete tabs, HTML ingestion via
BeautifulSoup, country and language selectors.

**S5 — Per-client data model.** Supabase auth, `clients` table, chat history.

**S6 — Website audit.** Crawler, checklist, PDF report, Brevo delivery.

**S7 — Knowledge base quality.** Article-level chunking replacing fixed-token
chunks, so "Article 32" retrieves cleanly. Added `article`, `article_title`,
`enforcement_date`, `status` and `provision_scope` to chunk metadata. Full
re-ingestion. Detection patterns: `Article N` (EN), `Article Ner` (FR),
`Artikel N` (NL). Articles over ~600 tokens split at paragraph boundaries,
never mid-sentence. Recitals chunked separately.

**S8 — Document generation.** Six types: privacy policy, cookie policy, DPA,
RoPA, incident response, AI transparency notice. DOCX/PDF/ODT output.

**S9 — File storage.** Supabase Storage, download and email from history.

### Phase 2 — Compliance engine (S10–S15)

**S10 — Gap assessment engine.** `gap_assessments` table with a `gaps` JSONB
field, per-regulation scores, PDF report.

**S11 — Abandoned 22 Oct 2026 (D-114).** Deferred, never built. Scoped at the time as data extraction from
uploaded documents to pre-fill generation, then explicitly deferred in the
same discussion before anything shipped. Confirmed 22 Sept: zero commits
reference S11 anywhere in git history, no code comment anywhere references
it either (every sprint from roughly S17 on leaves at least one), and no
feature resembling "extract data from an upload to pre-fill a form" exists
in the codebase today — `pages/documents.py`'s prefill comes from the
client profile, not an upload, and `chat.py`'s upload feeds RAG context,
not a form. A genuine gap in the sequence, not a lost record.

**S12 — Knowledge base live updates.** Approved regulatory alerts ingested into
Qdrant. Three-tier strategy: the summary is always embedded, full article text
attempted with graceful fallback.

**S13 — Client compliance dashboard.** Per-regulation status, document
checklist driven by the `gaps` JSONB, activity summary.

**S14 — Admin dashboard.** Client list, document/gap/chat counts, abuse
flagging at 20+ documents.

**S15 — Token tracking.** Middleware across every Mistral call site, logging to
`usage_logs` with cost calculation. Client vs internal usage split in the admin
BO.

### Phase 3 — Market-facing (S16–S20)

**S16 — Marketing website.** Framer, static. Wix Vibe evaluated and abandoned
(no edit control, no AI credits).

**S17 — Unified monitoring.** Regulatory monitor reading sources from a
`monitoring_sources` table; marketing monitor on Mistral's Agents API with
Premium Search (persistent agent `ag_019efe92f08e71a78d70f0f8b9230d29`);
LinkedIn draft generation; `monitor_runs` logging; admin BO page with four tabs.

*Three approaches failed first:* NewsAPI blocked server-side, Google News RSS
blocked, Mistral Conversations API parsing unreliable. The persistent Agents
API agent was the fourth attempt and is what works.

**S18 — UI and navigation redesign.** RECOSA branding, standalone login, dark
blue `#003366` sidebar with teal `#14C7D5` accents, hero-centred chat input,
account menu, KB management moved from the client app to the admin BO.

**S19 — Dynamic site + compliance.** Supabase Edge Function serving the
Compliance Pulse feed; custom cookie consent banner (Axeptio rejected on cost);
`cookie_consents` audit table; Privacy Policy, Cookie Policy and Terms pages on
recosa.eu.

**S20 — Trust messaging + Compliance Pulse wiring.** Framer connected to the
Edge Function via the FramerSync/AnySync plugin rather than a native CMS
collection. Markdown stored in Postgres, converted to HTML at the Edge Function
layer using `marked`, rendered through a Rich Text element. A second AnySync
collection filtered on `articles_only=true` exists specifically to stop Framer
generating blank UUID-slug pages for every feed item, which was polluting the
sitemap. Monitoring page gained freshness gating (auto-disabling publish and
email for items older than 21 days, with manual override), manual item entry,
and URL validation with a `KNOWN_UNRELIABLE_DOMAINS` blocklist.

### Phase 4 — Beta preparation (S21–S24)

**S21 — Audit trail, cookie reopen, source citations.**
`audit_log` table with RLS scoped so clients see their own company and admins
see all; `log_audit_event()` writing through the service-role client to bypass
RLS; hooks in document generation, gap assessment and website audit.
`session_id` and `sources` columns on `chat_history`, per-session history panel,
citations persisted and re-rendered. CNIL-mandated persistent cookie reopen
button on the Framer site.

*Three failures diagnosed during this sprint, all the same shape:* the audit
helper was never actually added to `database.py` (silent failure); the `audits`
table had RLS enabled with **no policies at all**, blocking every insert with
error 42501; and `save_audit` used a locally-defined anon client carrying no
session, so the insert-then-select-back pattern failed RLS even after policies
were added. This is the origin of decision **D-06**.

**S22 — Feedback and support ticketing.**
`answer_feedback`, `message_threads`, `messages`, `support_tickets`. A generic
`message_threads` table was chosen over purpose-built ticket threading so the
S48 document workflow comments can reuse it. Content-free Brevo reply
notification, throttled to the 0→1 unread transition. Deep-link `?ticket=`
capture at the top of `app.py`.

**S23 — Obligation catalogue unification.**
New `obligations.py` at repo root as single source of truth. The codebase had
**three competing obligation-to-document mappings that disagreed** — only
`gdpr_01` and `gdpr_07` appeared in all three, so a document scored in one view
was judged against a different obligation set in another. A live bug had the
dashboard keying RoPA as `"rop"` while everything else used `"ropa"`, meaning a
generated RoPA could never match its checklist row.

Also closed the EU AI Act gap: the registry had **zero** AI Act obligations
while recosa.eu sold AI Act coverage as one of three core regulations. Registry
went 40 → 54 (20 GDPR, 15 NIS2, 5 ePrivacy, 14 EU AI Act).

*Note:* stored `gap_assessments` rows were scored under the old logic. Re-runs
will not match historical numbers, and scores move upward.

**S24 — Vendor and system inventory.**
Seven tables. Reference: `reference_values` (92 vocabulary terms across 14
types), `vendor_catalogue` (20 vendors), `vendor_catalogue_activities` (26
suggested activities), `vendor_domain_patterns` (empty until S43),
`catalogue_principles`. Client data: `systems`, `processing_activities`,
`activity_systems`.

Pulled forward out of the onboarding redesign so the same vendor inventory is
built once rather than three times across the Tier 1 documents — Cookie Policy
needs the vendor table, DPA the sub-processor list, RoPA the processing
activities, and all three are views of one inventory.

**S25 — Template engine + Cookie Policy.**
First Tier 1 template. Markdown bodies (D-11), block renderers for tabular
content, merge fields with visible `[[ TO COMPLETE ]]` placeholders rather than
blocking generation. Proved the engine end to end.

**S26 — RoPA (controller and processor).**
Two documents, not one: the CNIL advises separate registers, and Art. 30(1) and
30(2) prescribe different content — eight items against five. Retired the
ambiguous `ropa` doc_type for `ropa_controller` and `ropa_processor`, which is
the precedent D-55 later relied on.

**S26A — DPA (Art. 28 processor clauses).**
Standard Contractual Clauses from Commission Implementing Decision (EU)
2021/915, downloaded from EUR-Lex and patched mechanically rather than
transcribed (D-42). Annex II, Annex III and Schedule 1 built from the S24
inventory, scoped to activities where `controller_role = 'processor'`.
Closed 3 Sept 2026.

**S26C — Multilingual activity text + structured retention.**
Client free text (`name`, `purpose`) became per-language JSONB; retention prose
became `retention_value` + `retention_unit` + `retention_basis_code`, with a
separate archive phase (D-49). New `translate.py` drafts second-language
versions under human review. Prompted by a French DPA carrying English text in
Annex II.

**S27 — Document register.**
`client_documents` extended, not replaced. Generation writes a draft; the
client puts it in force with an effective date they supply (D-58). Version
numbers assigned at adoption so drafts leave no gaps (D-57). Supersession
chains, retention dates, legal hold, and an auditor-facing compliance record
page. Closed 4 Sept 2026.

---

## 3. Current roadmap

Numbering has changed six times. **This is authoritative; older notes are
not.** The shift from the table previously here: D-09 inserted the document
register as S27 and moved everything below it by one, putting the beta gate at
S34.

**Delivered:** S1–S27, S28, S29, S29A, S30, S32, S33, S34, S36, S37, S38, S41, S42, S43, S44, S45, S47, S48, S49, S50, S51, S52, S53, S54, S55, S57, S59, S60, S61, S62, S63, S64, S65, S66, S71, S72, S74.

**Cancelled:** S11, S31, S35, S39, S40, S46 (replaced by S77), S58 (became Evidara).

| # | Sprint | Notes |
|---|---|---|
| S11 | Data extraction from uploads | Abandoned 22 Oct, never built. The useful half survives as S68 — D-114, D-131 |
| S31 | — | Cancelled |
| S35 | — | Cancelled |
| S39 | Migration to European infrastructure | Cancelled 22 Oct, replaced by S50 (S49 until D-115) — D-114 |
| S40 | GDPR deletion + session hardening | Cancelled 22 Oct, replaced by S51 (S50 until D-115) — D-114 |

| # | Sprint | Notes |
|---|---|---|
| ~~S28~~ | ~~Privacy Policy~~ | **Delivered 8 Sept.** Tier 1, no LLM (D-71) |
| ~~S29~~ | ~~Obligation register + task register~~ | **Delivered 8 Sept.** D-77 to D-79 |
| ~~S29A~~ | ~~NIS2 pack~~ | **Delivered 9 Sept.** D-80 to D-83 |
| ~~S30~~ | ~~DPIA + NIS2 risk assessment~~ | **Delivered 10 Sept.** D-84 to D-89 |
| ~~S32~~ | ~~UI/navigation rework~~ | **Delivered 18 Sept.** D-69, D-95 |
| ~~S33~~ | ~~Admin user management~~ | **Delivered 18 Sept.** D-90 to D-94 |
| ~~S34~~ | ~~Chat retrieval quality~~ | **Delivered 18 Sept.** Parts 1–2 shipped, Part 3 not needed. D-96 |
| ~~S36~~ | ~~Regulatory update → impact re-scoring~~ | **Delivered 21 Sept.** Also fixed the `source_revision` stamping bug the scope lock assumed away. D-101, see 3b |
| ~~S37~~ | ~~Subscribing and basic onboarding~~ | **Delivered 21 Sept.** Also fixed a second dependency bug: no code had ever written a `profiles` row. D-102 |
| ~~S38~~ | ~~Multi-user for Professional~~ | **Delivered 21 Sept.** `workspace_members` + RLS across 18 tables; two self-inflicted RLS bugs found and fixed pre-launch. D-103 |
| ~~S41~~ | ~~Audit rate-limiting~~ | **Delivered 21 Sept, ahead of its After-beta position.** Found the anonymous audit flow it protects is not reachable through `app.py` today. D-104 |
| ~~S43~~ | ~~Domain verification~~ | **Delivered 22 Sept, ahead of its After-beta position.** Requester email must match the audited site's own domain; re-keyed the reuse block to the site, not the requester. D-105 |
| ~~S44~~ | ~~Scheduled recurring audits~~ | **Delivered 22 Sept, ahead of its After-beta position.** First real GitHub Actions cron path in the app-facing product (`monitor_audits.py`); closes S42's real gap for the new path only. D-106 |
| ~~S45~~ | ~~Freemium single-page scanner~~ | **Delivered 22 Sept, ahead of its After-beta position — infrastructure only.** Standalone public quiz (`quiz/quiz_app.py`) and the `gap_results` wiring that lets a gap assessment reach the action plan, both built and verified. Growing `PROFILE_QUESTIONS` toward the 32-question calibration and actually deploying the quiz publicly are still open. D-108, see 3b. **30 Sept:** profile questions 9 → 31, reviewed and shipped (D-111). **22 Oct: public quiz deployed** at https://recosa-checklist.streamlit.app (entry point `quiz/quiz_app.py`, own `quiz/requirements.txt`, `APP_BASE_URL` secret → https://recosa.streamlit.app). Verified live: 10 questions, score and band, CTA opens the client app's login page. First load after idle takes ~10 s (Streamlit Cloud wake-up). **S45 complete.** |
| ~~S47~~ | ~~Advisory multi-client workspace~~ | **Delivered 18 Sept.** 9 pages, 1 orphaned duplicate deleted. D-99, see 3b |

**S32, S33, S34, S41, S43, S44 and S47 shipped ahead of S39 (originally numbered S31).**
The table's order is
planning intent, not a dependency graph. None of the seven depended on the
infrastructure migration — S32 needed no hosting change to ship, S33
needed a place to assign the new `subscription_tier` field by hand well
before support could wait on a migration, S34 is pure retrieval logic
against the existing Qdrant collection, S41 and S43 are self-contained
additions to one page each with their own new columns, S44 adds a new
cron script alongside the existing regulatory/marketing ones rather than
touching the migration's own infrastructure, and S47 was a bug fix forced
by the first multi-client account ever to exist, not scheduled work. Per
the renumbering rule below (*delivered sprints keep their numbers*), all
seven keep their numbers.

**S47 in particular jumped its own queue** — it was scoped post-beta (see
its own scope lock in 3b for why that stays the documented position going
forward) but shipped the same day it was found, because it was reported as
a live error rather than discovered by review. The scope lock's position
call is left as written; this is the one sprint in this log delivered
before its own stated position, and it is recorded that way rather than
quietly reordered.

**S41, S43 and S44 jumped their queue too, by direct request** — all
three scheduled After beta (below), all three asked for and delivered
before S39. Unlike S47 this was not a found error; the roadmap position
is left as originally written for the same reason S47's is: a sprint's
documented position records the plan at the time it was made, not a claim
that gets edited away once reality moves faster than it did.

**S42 stays scoped in conversation but not built as its own sprint.**
The real gap — `database.update_audit_path()` imported but never called,
so a generated PDF's Storage path never reaches its own `audits` row —
is now closed for the **new** S44 subscription path (`monitor_audits.py`
calls it correctly). The two **existing** Streamlit flows (logged-in and
anonymous) still don't call it; that retrofit remains S42's own, still
open, scope. **Closed 30 Sept — D-110.** Both flows now link the path.

### Next, in order (set 22 October 2026 — D-114)

1. ~~**S45** — finish: deploy the public quiz.~~ **Done 22 Oct:** live at https://recosa-checklist.streamlit.app, verified end to end.
2. **S47** — confirmed complete 22 Oct: all ten pages use `get_active_client`; no `.single()` or `clients[0]` client lookups remain.
3. ~~**S48** — finish: `CBEAPI_KEY` secret and a redeploy.~~ **Done 22 Oct:** verified in production.
4. **S49** — free checks to subscription funnel: NIS2 quiz and website check (added 22 Oct — D-115). **Built and live 22 Oct (D-116). Closed 18 Nov (D-181)**, nothing left open.
5. **S50** — migrate to production environment with EU sovereignty. **Waits until closer to the beta (D-141).**
6. **S51** — session hardening, the beta gate. GDPR deletion moved out to S69 (D-142).

**Set 5 Nov (D-142):** S51, then S52, then S56; S50 when the beta is near.

### Before the beta gate

Widened 21 September 2026 (see the renumbering note below): four sprints
originally stood between here and the gate, not two. Three of them are
now delivered the same day — S36 (D-101), S37 (D-102), S38 (D-103). One
remains. Priority changed, not the gate's own requirements — S40 is still
the only sprint that *is* the gate.

| # | Sprint | Notes |
|---|---|---|
| ~~S39~~ | ~~Migration to European infrastructure~~ | **Cancelled 22 Oct**, replaced by S50 — D-114, D-115 |
| ~~S40~~ | ~~GDPR deletion + session hardening~~ | **Cancelled 22 Oct**, replaced by S51 — D-114, D-115 |
| ~~S49~~ | ~~Free checks to subscription funnel~~ | **Built and live 22 Oct — D-116; part 2 (one form, result after confirmation, own site) built and tested live 26 Oct — D-119. Closed.** Verified live: website check, signup carry-over, quiz result email delivered. **Fully closed 18 Nov (D-181):** the website report email went out for real on 4 Nov (D-138); the copy review of the four free checks is done. New 22 Oct — D-115, scope lock in 3b. Two free checks, one principle — the NIS2 quiz and the GDPR website check: free to check, the full result by email or in an account. Optional email on the quiz sends the full result and records a lead; CTA carries the answers into signup; a registered account sees only its result, every other page leads to the subscribe page with a free trial |
| ~~S50~~ | ~~Migrate to production environment with EU sovereignty~~ | **Closed 16 Nov (D-179).** Production live on Scaleway since 12 Nov (D-172), Compliance Pulse moved 13 Nov (D-174), jobs running since 16 Nov (D-177). Carried as its own pre-beta item, not this sprint: leaked-password protection (open questions table). — **Started 9 Nov by request (D-157)**: runbook brought up to date, `deploy/provision.sh` ready (dry run checked); nothing created until the user approves the plan and its cost. Waited until then by choice (5 Nov, D-141). New 22 Oct, replaces S39 — D-114; S49 until D-115. D-67/D-68 still apply: self-hosted Supabase + containerised app on EU infrastructure |
| ~~S51~~ | ~~Session hardening~~ | **Closed 16 Nov (D-179).** The hour-long token refresh is confirmed in a real browser on production: back-office logins kept in use for 4 h 05 (13 Nov) and 2 h 49 (16 Nov) on one session. The PDF/ODT fallback was already in place (a failed conversion leaves the DOCX). — **Built and live 5 Nov (D-143)**: login kept across reloads and tabs, tested on Streamlit Cloud; left: a token refresh after an hour, in a browser. GDPR deletion moved out to S69. New 22 Oct, replaces S40 with the same scope — D-114; S50 until D-115. Includes the refresh-logs-out bug and the PDF/ODT fallback (section 7). **BETA GATE** |

### After beta

| # | Sprint | Notes |
|---|---|---|
| ~~S42~~ | ~~Audit report email delivery~~ | **Delivered 30 Sept, ahead of its After-beta position.** `update_audit_path()` now called by both existing flows. D-110 |
| ~~S46~~ | ~~Credit billing — Stripe, credits, annual~~ | **Closed 23 Nov (D-203), replaced by S77** (self-serve subscriptions with Mollie). Credits were already dropped (D-174); yearly billing is S74. — **23 Nov:** consider **Mollie** (NL, EU-licensed) over Stripe: no monthly fee, Bancontact and SEPA direct debit for recurring B2B, subscriptions included; Stripe = 1.5% + €0.25 per EEA card + 0.7% Billing, no monthly fee. was S43. Meters shipped in S27. Design: section 6 (Commercial model) — kept there as the plan for when this sprint is built, marked superseded 13 Nov (D-174) because today's app and website have no credits, top-ups or usage limits |
| ~~S48~~ | ~~Onboarding redesign~~ | **Delivered 1 Oct, ahead of its After-beta position.** Registry lookup (BE, FR), website + DNS scan, suggest-and-confirm; one shared new-client form. D-112. **22 Oct: verified in production** — secrets were already set and the app already ran with `dnspython`; a live BE lookup created a client with legal name, form, number and address from CBEAPI, and the scan that followed found Microsoft 365 from MX + SPF evidence, with no errors. **S48 complete.** |
| ~~S52~~ | ~~Document branding~~ | **Closed 18 Nov (D-182):** a Privacy Policy generated from the Documents page on production came out branded — logo in the page header, Arial, the company's footer line and no RECOSA line. — Open until then (16 Nov, D-179): none had ever been generated with branding on. **Built 5 Nov (D-144)**: logo, colour, font, footer line per company, Professional and up. was S51 until D-115; was S49 (22 Oct), S45 before. Theme only |
| ~~S53~~ | ~~Breach notification workflow~~ | **Built 22–23 Oct — D-117 (part 1), D-118 (part 2: incident team, documented flow, legal gaps).** Verified live 23 Oct (alert email received). All four reporting channels confirmed (CNIL on 26 Oct). Legal review of the procedure v2 and the draft texts approved by the user on 26 Oct. Real reminder email sent and received 26 Oct (no repeat on a second run). **Closed 26 Oct.** Taken ahead of S50/S51 by request. was S52 until D-115; was S50, S46 before. Follows the S29A procedure |
| ~~S54~~ | ~~Enterprise multi-seat/multi-division~~ | **Delivered 28 Oct, ahead of its After-beta position, by request.** Groups, roles (admin, contributor, read-only) enforced in RLS, group overview, full audit trail. D-128, scope note in 3b. was S53 until D-115; was S51, S48 before |
| ~~S55~~ | ~~AI Act Quick Check — third free check~~ | **Closed 4 Nov.** Built 3 Nov (D-132), then the free check redesign, navigation, more NIS2/AI Act questions and the GDPR Quick Check (D-133 to D-137); live walk-through 4 Nov; real sign-up 4 Nov — four checks, four emails, four leads. New 3 Nov — D-131. The public app's third check, next to the website check and the NIS2 Quick Check, built the same way: about 8 questions (AI tools in use, staff AI literacy, a list of AI tools kept, chatbots, AI-made content published, AI in hiring or HR, banned practices), a score and a locked breakdown, the full result by email after confirmation, and the answers declared in the register against ai_01–ai_11. `?check=ai` deep link; the scope step sends AI users to it. Upsell into S60/S61 |
| **S56** | **Enterprise routing + in-app messaging** | **Open (checked 16 Nov, D-179):** the colleague's side — a second person seeing the assignment in their Inbox. Notifications so far all went to one person. **Built 5 Nov (D-145)**: assign tasks and incidents, routing rules per area, comments, inbox. Live test waits for a company with two people. was S55 until D-131; S54 until D-115; S52, S49 before |
| ~~S57~~ | ~~Buffer/LinkedIn integration~~ | **Closed 6 Nov (D-147, D-149)**: LinkedIn drafts to Buffer — queue, schedule or draft; plain text, source line or first comment (the first comment needs a paid Buffer plan), a real RECOSA mention, a RECOSA image. Tested live. was S56 until D-131; S55 until D-115; S53, S50 before |
| ~~S58~~ | ~~Monitoring sources + competitive monitoring~~ | **Closed 6 Nov, not built here — D-148.** Competitive and source monitoring became Evidara, a separate SaaS tool in development. New regulators for a country arrive with that country's localization (S64 since D-152). was S57 until D-131; S56 until D-115; S54, S51 before |
| ~~S59~~ | ~~Customer accounts and subscription history~~ | **Closed 18 Nov (D-183):** a plan change saved from the back office Companies page on production, written as a dated period, followed by the client app, then switched back. One display bug found (trial end shown a day late), not fixed. — Open until then (16 Nov, D-179). The real sign-up and trial start is done (production, 12 Nov). **Scope locked 9 Nov (D-151); registered as S70, made S59 the same day by request (D-152). **Built and live 9 Nov** (d679c36, 922e96c): accounts with dated history, Companies page, Users reworked; checked live in both apps. Open: a real sign-up and trial start, and a first plan change saved from Companies.** From the back office review (D-150, points 1–3). The plan, status, trial and contract contact move from the person to a customer account (the contracting party) with one or more companies under it, and every change is a dated period in a history. A Companies page in the back office. S46 (Stripe) later plugs payments into it. Scope lock in 3b |
| ~~S60~~ | ~~Skills matrix and training register~~ | **Closed 16 Nov (D-179)**, nothing left open. — **Built 10 Nov (D-159)**: Training page (matrix, people, sessions, documents), five requirements as reference data, register derivation for gdpr_13 / nis2_09 / ai_01, action-plan tasks, training plan and attendance attestation PDFs (EN/FR), monthly content-free reminder. Walked through locally 10 Nov (person, session, attendance, matrix, register, action plan); test data removed. was S59 until D-152; was S58 until D-131; S57 until D-115; S55, S52 before |
| ~~S61~~ | ~~AI Act three-layer inventory~~ | **Closed 16 Nov (D-179)**, nothing left open. — **Built 10 Nov (D-160)**: AI inventory page (use cases, AI systems, models); risk class worked out from the answers (Art. 5, Annex III with Art. 6(3) and the profiling rule, Art. 50); role per use with the Art. 25 switch to provider; register derivations for nine AI Act obligations; action-plan tasks. Walked through locally, test data removed. was S60 until D-152; was S59 until D-131; S58 until D-115; S56, S53 before |
| ~~S62~~ | ~~AI deployer pack: AUP + Human Oversight + AI Transparency Notice~~ | **Closed 16 Nov (D-179)**, nothing left open. — **Built 10 Nov (D-161)**: three templated documents (EN/FR) built from the S61 AI inventory, the Systems DPAs and the S60 Training page; the transparency notice moves off the LLM path; one new field, who approves new AI tools. Generated from live data by script; page and Documents menu checked in the app 10 Nov. was S61 until D-152; was S60 until D-131; S59 until D-115; S57, S54 before. Needs S61's inventory to describe |
| ~~S63~~ | ~~Annual compliance report~~ | **Closed 16 Nov (D-179)**, nothing left open. — **Scoped and built 10 Nov (D-162)**: one templated report (EN/FR) for the management body over a chosen period (default the last 12 months): score per regulation and what is not in place (as at today), documents put in force or replaced, incidents and late notifications, training, AI uses by risk, actions opened/closed/open, regulatory changes notified (in the period); a sign-off block. Generated from live data by script; page checked. was S62 until D-152; was S61 until D-131; S60 until D-115; S58, S55 before |
| **S64** | **Localization — languages per country, and a checklist per country added** | **Closed 13 Nov (D-173).** Delivered: the locale model (no borrowing across countries; nl-NL = nl-BE for now), the 10-item checklist per country (BE, FR, NL, LU), Dutch labels, 13 of 14 templates in Dutch as drafts, and the French/Dutch interface and emails (D-163–D-171). BE and FR are the target markets for the current beta push and need nothing further here. The rest — NL/LU's own country data, the official Dutch SCC text, and a lawyer's review of the Dutch templates — continues as **S72**, not carried here open-ended. was S63 until D-152; **Rescoped 6 Nov (D-148)**, was *Dutch language support*. First use: Benelux. Scope note in 3b. was S62 until D-131; S61 until D-115; S59, S56 before |
| ~~S65~~ | ~~RoPA consistency checks~~ | **Closed 23 Nov (D-201):** checked in the app on a copy of the demo company — the checks panel lists its points per activity. — **Built and deployed 18 Nov (D-186).** Eight advisory rules (`ropa_checks.py`), on the RoPA page, the activity form and the action plan; `readiness()` now accepts structured retention. Scope in 3b (under its old number S60). was S64 until D-152; was S63 until D-131; S62 until D-115; S60, S57 before. Depends on S26C |
| ~~S66~~ | ~~Cookie Policy purpose granularity~~ | **Closed 23 Nov (D-201):** the purposes show on the system form, one row each with a description per document language. — **Built and deployed 18 Nov (D-187), migration on dev and production.** One Cookie Policy row per vendor and purpose (`system_cookie_purposes`, a new `cookie_purpose` vocabulary), entered on the system form; a system with none renders as before. Scope in 3b (under its old number S61). was S65 until D-152; was S64 until D-131; S63 until D-115; S61, S58 before |
| **S67** | **Compliance heartbeat — scheduled checks** | **23 Nov (D-201):** runs every night on production without errors, nothing found so no email (correct); a dev dry run finds a system tied to no activity. Left: one real email seen. **26 Nov (D-218): the website-drift crawl built and deployed; its first finding should send the first real email on 27 Nov at 03:40 UTC.** — **Built and deployed 18 Nov (D-188), nightly from 19 Nov 03:40 UTC.** Nightly `monitor_heartbeat.py`: stale legal holds, superseded versions nearing deletion, documents not reviewed in a year, systems tied to no activity — to the action plan, and one content-free email per company at most weekly. Website-drift crawl not built. Scope in 3b (under its old number S62). was S66 until D-152; was S65 until D-131; S64 until D-115; S62, S59 before. `hold_set_on` shipped |
| S68 | Evaluate a Streamlit alternative | was S67 until D-152; was S66 until D-131; S65 until D-115; S63, S60 before. Added 18 Sept. See the note below |
| S69 | Import existing documents into the inventory | **On hold 23 Nov, by request.** was S68 until D-152; New 22 Oct (S66 until D-115, S67 until D-131). Read a client's existing privacy policy or RoPA to suggest vendors, systems and activities, suggest-and-confirm as in S48. The useful half of abandoned S11 — D-114 |
| **S70** | **GDPR deletion** | **Partly done 27 Nov (D-222), deployed:** an expired trial goes read-only, then no access from day 45, then is deleted on day 60 (`account_deletion.py`, `delete_trial_account`); the audit-trail question is settled (it ends with the company, a DELETE allowed only inside that function). The privacy policy and terms describing it were published 27 Nov (f24b716). **Left:** deleting a paying customer's account (flow 5, 120 days) and a user's own "delete my account". — was S69 until D-152; New 5 Nov, moved out of S51 (the beta gate) by request — D-142. Deleting an account or a company and its data; includes deciding how a deleted company's audit trail ends (the append-only trigger, D-128). Its place before or after the beta is still to decide |
| ~~S71~~ | ~~CRA reporting on the incident clock~~ | **Closed 23 Nov (D-201):** the CRA question saves on Obligations, and a vulnerability incident shows the CRA track (24 h, 72 h, 14 days after a fix, inform users). — **Built and deployed 18 Nov (D-189).** A third track on the incident clock (CRA Art. 14, checked against the OJ text), the manufacturer question on Obligations, English-only drafts for ENISA's platform. — **Scoped 10 Nov (D-158)**, not locked: `scope/s71_cra_reporting_scope.md`. CRA Art. 14 reporting (24 h / 72 h / final) through ENISA's Single Reporting Platform, in force since 11 Sept 2026, as one more track on the S53 clock. Full CRA stays later. Place to decide: before S60 if a client makes products with digital elements |
| **S72** | **Localization — the rest of S64** | **Closed 18 Nov (D-190), deployed.** NL and LU country data; the Dutch DPA from the official OJ text — all 14 templates now exist in Dutch. The lawyer's review split off as S75. New 13 Nov (D-173), the remainder split off when S64 closed. Netherlands and Luxembourg's own country data (authorities, channels, sources — not borrowed from Belgium); the official Dutch SCC text for the DPA; a Belgian lawyer's review of the 13 Dutch templates and the Dutch reference labels (removes the draft banner). Not blocking the BE/FR beta push |
| S73 | Leave Framer | New 13 Nov (D-173), not locked. By the user: price (per-locale add-on cost) and loss of control — Compliance Pulse's display rules live inside Framer's own CMS/page config, duplicating logic the self-hosted `compliance-pulse` Edge Function already owns cleanly. Direction only: self-host the marketing site (candidate: a static site on the same Scaleway box, alongside the app) and render Compliance Pulse directly from the Edge Function, dropping the Framer/AnySync layer. Not scoped — pick up once the beta push isn't the priority |
| S75 | Lawyer's review of the Dutch texts | New 18 Nov (D-190), split off S72 by request — the one part no code can do. A Belgian lawyer reviews the 13 Dutch templates (`templates/nl_BE/`), the Dutch reference labels, and the Dutch DPA's cover and annexes (its clauses are the official text); the reviewer removes each draft banner and the file is loaded again (`load_template_nl.py`). Not blocking the BE/FR beta |
| S77 | Self-serve subscriptions and payment — Mollie | New 23 Nov (D-203), replaces S46, not scoped. By the user: the customer chooses and pays alone, with no action from RECOSA. Starting points: the customer picks plan and cycle (S74: monthly, or yearly at 11 months) and pays on Mollie's hosted checkout (card, Bancontact, SEPA direct debit; the first payment creates the mandate, then a Mollie subscription renews it); Mollie's webhook writes the account period (`change_account`: active, plan, cycle) — the trial ends into "active" without a ticket; failed or cancelled payments lead to "expired" after a grace period; monthly → yearly at any time (prorated), yearly → monthly and downgrades at the end of the paid term; the subscribe page's "Request" buttons become "Subscribe". **Invoices and Peppol (23 Nov, by the user): the owner already uses Billit (creagent), a Belgian invoicing tool and certified Peppol access point with an API.** Direction: Mollie takes the payment; on each paid webhook RECOSA creates the sales invoice through Billit's API and Billit sends it over Peppol (numbering, VAT, reverse charge for EU B2B outside Belgium, accountant's copy all stay in Billit); RECOSA keeps the Billit invoice reference so the client downloads it from Account. Mollie is not assumed to be a Peppol access point (to check). To decide: which legal entity invoices RECOSA (creagent's Billit account or a separate one); the owner alert for a paying client (D-201) then fires from the real payment. Costs: no monthly fee, per-payment fees only (check Mollie's current rates). Needs a Mollie account (KYC of RECOSA) and test keys first |
| **S76** | **Company size from filed accounts — NBB (BE)** | **30 Nov:** the NBB helpdesk replied with a form to complete; the user completed it 30 Nov. The NBB's answer (30 Nov): a CLIENT_ID will be sent; the technical user (the user) creates a profile on developer.cbso.nbb.be; the NBB checks the CLIENT_ID and approves the request for the product. Then the key goes in `NBB_CBSO_KEY` and one real lookup confirms the JSON shape. Waiting for the CLIENT_ID. — **23 Nov:** self-registration on developer.cbso.nbb.be is switched off (the sign-up returns "User registration is not supported", shown as "Server error"); access is requested from helpdesk.ba@nbb.be — draft given to the user. **Built 23 Nov (D-202), not live until the NBB key is set:** the user subscribes on developer.cbso.nbb.be (Authentic Data) and the key goes in `NBB_CBSO_KEY`; the first real call confirms the JSON shape. New 20 Nov (D-199), not scoped. At onboarding (and once a year), read a Belgian company's latest filed annual accounts through the NBB's free **Authentic Data Query** web service (by CBE number → filing references → JSON, XBRL filings since 4 Apr 2022) and pre-fill the average number of employees (FTE) and turnover where filed. Uses: the NIS2 size test (50 staff / €10 M) pre-filled rather than declared; a nudge when the training register (S60) lists fewer people than the filed FTE; the 250-employee mark in the GDPR reasoning (Art. 30(5)); size shown as a filed fact. First step before building: one test call to confirm where the employee figure sits in the JSON. Needs the NBB subscription form and a developer account (developer.cbso.nbb.be). Limits: Belgium only; accounts lag 6–18 months; sole traders and most non-profits file none |
| ~~S74~~ | ~~Yearly plans — push customers to commit for a year~~ | **Built 23 Nov (D-202).** Billing cycle on the account and its periods; Yearly/Monthly switch (yearly first) on the subscribe page; prices next to each other on sign-up; cycle, price and commitment end on Account; cycle in the back office. Payment itself stays S46. — **Pricing rule decided 23 Nov:** classic SaaS, each plan per month or per year, the year at 11 × the monthly fee (one month free): Starter €539/year (vs €588), Professional €1,639/year (vs €1,788). Replaces the ~10× sketch below. New 18 Nov (D-185), not scoped. By the user: a yearly tariff next to the monthly one for each plan, priced and presented so a year is the obvious choice. Starting points: section 6 already sketched annual at ~15–17% off, framed as "2 months free" (~€490 Starter, ~€1,490 Professional), monthly→annual any time with proration, downgrade only at period end; S59's account periods give the dated record of a yearly term. Overlaps S46, whose title includes "annual": which sprint takes yearly billing is to decide when either is scoped |

**S47 is not reused.** It stays retired as the Advisory multi-client
workspace fix, delivered 18 September — the renumbering below skips
straight from S46 to S48 rather than walk through it.

### Renumbering, 10 September 2026

Five letter-suffixed sprints and two reorderings had left the numbers telling a
different story from the priorities. **Delivered sprints keep their numbers** —
they appear in commit messages, template `sprint` fields and change notes that
cannot be rewritten, so S26A, S26C, S28, S29, S29A and S30 are unchanged.

Everything unshipped was renumbered from S31. Relative order was preserved
except for three deliberate changes:

| was | now | why |
|---|---|---|
| S32A | S31 | Infrastructure was buried behind a letter suffix; it precedes the gate |
| S31 | S35 | Chunk allocation is chat ranking quality, not a blocker (D-70) |
| S28A | S54 | The AI deployer pack needs the AI Act inventory to describe |
| S49 + S54 | S51 | Merged — both touch the same admin pages, and two sprints editing one page in sequence is how one silently reverts the other |

*136 references were updated across this file. Anything written before this
date — an issue, a commit message, a note elsewhere — uses the old numbering.*

**S34 (renumbered from S35 on 18 Sept — D-96) — what it should actually be.**
The sequencing note here previously warned that S28, S29 and S30 would ship
LLM inserts against an unvalidated
retrieval layer. All three have shipped, S28 turned out to need no LLM at all
(D-71), and S29A's inserts run at authoring time under human review (D-81). The
warning is spent.

What replaces it, from the 8 Sept diagnostic and a survey of current RAG
architectures (10 Sept): **the problem is narrower than "our RAG needs
upgrading", and three cheap things beat one expensive one.**

Retrieval answered from the right regulation in 7 of 9 queries. Both failures
were NIS2 questions phrased the way a client would ask them, and both returned
*defensible* answers from another regulation — GDPR Art. 33 genuinely does
answer "do I have to tell anyone if we get hacked".

In priority order, each measured before the next is built:

1. **Metadata filtering from the client profile.** The cheapest item and half
   built: `retrieve(regulations=[...])` exists (D-70) and chat passes nothing.
   RECOSA knows each client's applicable regulations, entity class and sector.
   A NIS2 chunk should not reach a client not subject to NIS2.
2. **Query decomposition for multi-regulation questions.** The one that fixes
   both observed failures. "Do I have to tell anyone if we get hacked" *is* two
   questions — Art. 33 and Art. 23 — and answering both is correct rather than
   a workaround. It is what the S29A breach procedure already does in document
   form.
3. **Hybrid dense + BM25.** Legal text is full of exact tokens — "Annex III",
   "Art. 21(2)(d)", "essential entity" — that embeddings blur. Would not have
   fixed the two misses; helps a different class.

**Considered and rejected for now**, with reasons, so they are not
re-proposed:

- *Self-RAG / Corrective RAG* — a grading loop and re-query per question. For a
  few hundred questions a day against a retriever already at 7/9, that is
  latency and Mistral spend for an unmeasured gain.
- *Graph RAG* — regulations genuinely are a graph (articles → recitals →
  guidelines, obligations cross-referencing each other) and this is the most
  interesting of the rejected options. Building and maintaining one over four
  regulations is a sprint on its own for a benefit not yet measured.
- *Agentic / Multi-Agent RAG* — solving team-scale research problems RECOSA
  does not have.

*Source note:* the taxonomy came from a Medium survey of seven RAG
architectures. Useful for naming things, thin on benchmarks and on when the
extra cost pays for itself. **Its own conclusion is the usable part — pick the
architecture that fits the problem — and ours is narrower than the article's
framing suggests.**

**Unnumbered, still to be slotted:**
- ~~**Task register**~~ — now part of **S29**. Retained here for context: Unresolved work is
  currently surfaced where it is found and nowhere else: `readiness()` gaps,
  outstanding `[[ TO COMPLETE ]]` placeholders, S60 findings, unreviewed
  translations (S26C), S62 heartbeat findings. A client cannot see everything
  outstanding in one place and an auditor cannot see that a gap was found on
  one date and closed on another. **Three sprints already depend on it.**
- ~~UI/navigation redesign~~ — now **S32** (D-69).
- ~~Pinning the remaining `requirements.txt` packages~~ — **Done 18 Sept.**
  `openpyxl==3.1.5`, `pandas==3.0.6`. Verified locally, not yet against both
  live deployments — see the file's own header note.

**Post-S53 backlog:** DB schema import tool; NIS2 vendor risk register (extend
to third-party AI tools); compliance calendar; public compliance badge; RECOSA
trust page; SSO/SAML; document diffing; register export as a document.

### Renumbering, 18 September 2026

Two changes. Nothing below S37 moves.

**S32 and S33 close.** Numbers unchanged — delivered sprints keep theirs. See
D-95 (S32) and D-90 to D-94 (S33).

**S34 and S35 swap.** Chat retrieval quality (D-70) was S35, scheduled after
the beta gate; it becomes **S34**, moved ahead of it. GDPR deletion + session
hardening was S34, the gate itself; it becomes **S35** and stays the gate —
reached one sprint later than before. Full reasoning, including why this
reverses D-70's own 8 September call not to bring it forward, is in D-96.

**S60 — evaluate a Streamlit alternative — added.** Unscoped and not
beta-blocking; added because the cost of staying on Streamlit has come up
repeatedly across this sprint and nowhere in this log tracked it as a live
item. D-69 already commits to Streamlit through S32 and through the pre-beta
window specifically, on the grounds that a rewrite before beta is months, not
weeks — S60 is the sprint that revisits that call once beta is behind it, not
a reversal of D-69 now. D-61's discipline is what makes the eventual answer
cheap regardless of which way it goes: every compliance verdict already lives
in pure modules with no Streamlit in them, so a front-end swap is a rendering
job, not a re-derivation of the rules. Candidates not yet evaluated. Last in
the numbered list deliberately — nothing else depends on it, and nothing
about it is designed yet.

### Renumbering, 21 September 2026

Priorities changed, not just numbers this time — the first renumbering in
this log driven by a straight request to reorder by what matters now, not
by a scheduling accident (letter suffixes, a bug jumping the queue) needing
a name.

**The beta gate widens from two sprints to four.** Previously only S31
(infrastructure) and S35 (GDPR deletion + session hardening, the gate
itself) stood between here and beta. Two more now sit ahead of the gate,
by request: **S38** (multi-user for Professional, was S37) and a **new
S37** — subscribing and basic onboarding — inserted ahead of it. The gate
itself does not change what it requires; what changes is that beta now
also waits on these two, which it did not before. Recorded as a decision,
not implied by the table: see D-100.

**S37 is new, not a rename.** Checked against every existing sprint before
adding it — neither S46 (Stripe billing, ex-S43) nor S48 (onboarding
redesign, ex-S44) covers it. S46's own written scope (section 3b) is
metering and pricing rules only, never the signup/checkout UX. S48 is
explicitly scoped as *"auto-detection layer only"* — it assumes a baseline
onboarding already exists and only makes it smarter; no baseline exists
today (confirmed by reading the codebase, not assumed — "onboarding" appears
nowhere except as a support-ticket category label). S37 is that missing
baseline: signup and plan selection. **Not** real payment processing —
that stays at S46, deliberately kept separate so a client can pick a plan
before Stripe integration exists, on whatever manual/admin-assigned
mechanism S33 already built.

**Straight renumber for everything else, in the same relative order,
skipping S47.** S47 is retired — the Advisory multi-client workspace fix,
delivered 18 September — and per the rule above, a delivered sprint's
number is never reused. The mechanical renumbering below would otherwise
walk straight through it (old S44 would have landed on S47); it skips to
S48 instead, and everything after shifts by one to accommodate both that
skip and the two new insertions ahead of the gate.

| was | now | why |
|---|---|---|
| S31 | S39 | Infrastructure migration, pushed behind S37/S38 by request |
| S35 | S40 | The beta gate itself, reached later — see above |
| S37 | S38 | Multi-user for Professional, pulled ahead of the gate |
| S38–S46 | S41–S46 | Straight shift, one lower each, to make room for S37 above S38 |
| S44 | S48 | Onboarding redesign — skips S47 (retired, delivered) |
| S45–S60 | S49–S63 | Straight shift, two lower each, carrying the S47 skip forward |

*136 references were updated across this file at the 10 September
renumbering. This one touches fewer — S36's own content and every
S26A/S26C/S28–S34/S47-era decision entry are historical and left as
written, per the same rule that has applied every time this log has been
renumbered.*

### Renumbering, 22 October 2026

By request (D-114). S39 and S40 are cancelled and replaced by two new
sprints placed at S49 and S50, directly after the last delivered sprint
(S48). Every unshipped sprint from the old S49 shifts two higher, in the
same relative order. Delivered sprints keep their numbers; S46 (Stripe)
is below the insertion point and is unchanged.

| was | now | why |
|---|---|---|
| S39 | S49 | Cancelled and replaced: *Migrate to production environment with EU sovereignty* |
| S40 | S50 | Cancelled and replaced with the same scope; still the beta gate |
| S49–S63 | S51–S65 | Straight shift, two higher each |
| S11 | S66 | S11 abandoned; its useful half added as a new sprint at the end |

**Same day, second insert (D-115).** The quiz-to-subscription funnel
goes in at S49, ahead of the migration; everything from the S49 above
shifts one higher. Final mapping for 22 October:

| before 22 Oct | after D-115 |
|---|---|
| — | S49 Quiz-to-subscription funnel (new) |
| S39 | S50 Migrate to production environment with EU sovereignty |
| S40 | S51 GDPR deletion + session hardening — beta gate |
| S49–S63 | S52–S66 (three higher each) |
| S11 | S67 Import existing documents into the inventory |

*Only the roadmap tables and section 7 were updated. Every other mention
of S39–S63 in this file (scope locks in 3b, decision entries, gotchas)
uses the numbering in force when it was written — map it through the
table above. The file `scope/s49_monitoring_sources.md` predates even the
10 September renumbering: its subject is now S56.*

### Renumbering, 3 November 2026

By request (D-131). The AI Act Quick Check goes in at S55, the first
unshipped number after the last delivered sprint (S54). Every unshipped
sprint from the old S55 shifts one higher, in the same relative order.
Delivered sprints, S50–S52 and S46 are below the insertion point and keep
their numbers.

| was | now | why |
|---|---|---|
| — | S55 | New: *AI Act Quick Check — third free check* |
| S55–S67 | S56–S68 | Straight shift, one higher each |

*Only the roadmap tables and the open rows of section 7 were updated, as
before. Every other mention of S55–S67 in this file uses the numbering in
force when it was written. `scope/s49_monitoring_sources.md` is now S58.*

### Renumbering, 9 November 2026

By request (D-152). *Customer accounts and subscription history*, scoped as
S70 the same day, goes in at S59, the first unshipped number after the last
closed sprint (S58). Every unshipped sprint from the old S59 shifts one
higher, in the same relative order.

| was | now | why |
|---|---|---|
| S70 | S59 | *Customer accounts and subscription history*, built now |
| S59–S69 | S60–S70 | Straight shift, one higher each |

*As before, only the roadmap tables and the open rows of section 7 were
updated; every other mention of S59–S69 in this file uses the numbering in
force when it was written (so D-148's "S63 Localization" is now S64, and
D-142's "S69 GDPR deletion" is now S70).*

---

## 3b. Sprint scopes and research

Detail behind the roadmap table above: scope locks for sprints not yet started,
the competitor research they came from, and the open checks and deferred items
they carry.

*Written 3–8 September 2026. Folded in from working documents — the roadmap
table alone had the sprint numbers and none of the reasoning.*

### S27 — Document register — SCOPE LOCK

**Position:** after S26C, before S28. Pre-beta.
**Strategic, not cosmetic (D-09).** This is the sprint that makes regulatory
update propagation possible: without a register, RECOSA cannot answer "which
clients are running the old version of this template".

---

#### The model, and where the Git analogy breaks

Immutable versions, a chain, one current head per key, metadata about what
changed. That part transfers.

Where it breaks: **Git diffs text it can read.** Uploaded documents are
deliberately opaque — no parsing (recorded in the S27 line since it was first
registered). For an uploaded document RECOSA has bytes and a filename, so it
cannot say what changed. See "Change notes" below, which splits on exactly this.

---

#### Key and status

**Primary key is (client_id, doc_type, language).** Not (client, doc_type).

A French policy adopted while the English one is still draft is a real state
and the dashboard has to express it — "Policy X is in force in FR, outdated in
EN, not available in NL". Collapsing language into one row makes that
unsayable.

Status: `draft` / `in_force` / `superseded` / `archived`.

**One `in_force` row per key, many superseded ones.** A partial unique index on
`(client_id, doc_type, language) WHERE status = 'in_force'` expresses it, but
**partial indexes cannot serve as `ON CONFLICT` arbiters (42P10)** — a
constraint already recorded in this log. Adoption must therefore be an explicit
transition (supersede the current head, then insert), not an upsert. Design for
that from the start.

---

#### Generation is not adoption

Two distinct artifacts, and conflating them is the main design risk.

- **Generated document** — produced by the template engine. RECOSA knows its
  template version, source revision and every merge value.
- **Adopted document** — what the client actually operates under. Often the
  generated one; sometimes a revision that came back from counsel and was
  uploaded.

The register tracks the second and points at the first. A client generates a
DPA, sends it to counsel, gets it back changed, uploads the revision — *that*
is the in-force version.

**Consequence to state on the register's face:** once a reworked document is
uploaded, RECOSA can no longer score it, cannot tell whether counsel removed a
clause, and cannot propagate a regulatory update into it. The register must say
so rather than implying the uploaded document is still covered. An auditor
reading the page should be able to tell which documents RECOSA vouches for the
structure of and which it merely holds.

---

#### Stamping

Every register row carries, at **adoption** and not merely at generation:

- `template_id`, `template_version_id`, `source_revision`
- `effective_from` — the date the version began to apply, which is a client
  fact and not `created_at`
- `published_at` where the document is published (cookie policy, privacy
  policy) — evidence of when it actually appeared
- `superseded_by` / `superseded_on`
- `origin`: `generated` | `generated_then_revised` | `external`
- `language`

`source_revision` is the S36 hook: when a template's source revision bumps
because the underlying law changed, the register is what identifies every
client still on the old one.

---

#### Change notes

**Split on what RECOSA can actually know.**

**Generated → generated: computed, deterministic, free.** No LLM. RECOSA holds
the previous template version, the new one, and both sets of merge values, so
the note is exact: *"Clause 7.7(a) notice period changed from 30 to 60 days;
Annex II gained Payroll administration; template updated to source revision 2
(Commission Decision amended)."* Produced in every document language from the
same structured facts. For a document that goes to counsel, a computed note is
strictly better than a generated one — no hallucination surface, no review
burden, no cost.

**Generated → uploaded revision, or uploaded → uploaded: RECOSA knows a human
changed something and nothing more.** It says exactly that. The client can
write their own note, and should be prompted to.

**Optional analysis of an uploaded revision — on request, never automatic.**
A button ("Analyse changes"), not a background job. Reverses the no-parsing
rule for that document only, at the client's instruction.

- Never automatic, because a wrong summary of a legal change is worse than no
  summary, and because parsing a document the client uploaded is a thing they
  should ask for rather than have happen to them.
- Output is explicitly marked as a machine reading of a document RECOSA did not
  produce, and is advisory — the same posture as `machine_unreviewed`
  translations in S26C.
- **Metered from day one.** Billing is S46, but the counter is S27: an
  `analysis_runs` record per invocation with client, document version, tokens
  and outcome. Retrofitting usage tracking after a feature ships is how you end
  up guessing at historical volumes when pricing it.
- Tier-gated at the switch level in S27, with the tier itself defined in S46.

---

#### External and user-generated documents

The register holds documents RECOSA did not produce, because the objective is
to be the single source of truth for compliance across the regulations covered.
A client with a counsel-drafted DPIA has a real compliance document, and an
auditor page that cannot show it is incomplete.

Two consequences:

- **They cannot be scored.** No template, no obligations mapping. The auditor
  page must distinguish structurally vouched-for documents from held ones.
- **`doc_type` needs values for them.** Append-only convention applies: add
  codes, never allow null. At minimum an `external_other` with a client-supplied
  label; better, codes for the documents RECOSA does not yet generate but
  expects to see (DPIA before S30, training records before S55).

---

#### Retention of superseded versions

**Default: retained, not deleted.** Reversing the earlier "delete to save
space, pay to keep longer" model — see the note at the end.

There is no GDPR rule stating a retention period for superseded transparency
notices. The requirement is Art. 5(2) accountability: the client must be able to
demonstrate what information it provided at the time the processing took place.
A complaint in 2027 about processing in 2024 is answered by the 2024 policy, not
the current one.

Working rule to implement, **configurable and displayed with its reasoning
rather than asserted as law** (D-50, D-51 — RECOSA does not state legal periods
it has not verified):

> Historical versions of privacy notices, cookie policies and other
> transparency notices are retained for five years after they cease to apply,
> unless a longer period is required by a pending or reasonably anticipated
> complaint, investigation, audit or proceeding.

Requirements that follow:

- **Legal hold.** A flag that suspends deletion regardless of age, for a
  document relevant to a live matter. Without it the retention rule deletes
  evidence during the proceeding that needs it.
- **Archive as it appeared** — the rendered artifact with its own version number
  and effective date on it, not a re-render from current data. A re-render is
  not evidence of what the client published.
- **Historical versions are never presented as current.** A rendering rule, and
  a real risk once superseded versions are downloadable.
- **Cookie policies are the strict case.** The Belgian DPA is reported to
  expect retained previous versions, dated and version-numbered, together with
  evidence of how the consent mechanism evolved. That last item is not a
  document — it is configuration history, and RECOSA does not hold it today.
  **Open: does S27 store cookie-banner configuration history, or is that S61?**
- **VERIFY BEFORE SHIPPING.** The Belgian DPA guidance above and the five-year
  figure come from a working note, not from a checked primary source. Both are
  reasonable; neither should become a product default that tells a client what
  the law requires until confirmed. Same standard as D-42 and D-51.

**Deletion, when it happens, keeps the metadata.** Version number, effective
dates, change note, who adopted it, when it was superseded. But state plainly at
the point of deletion that **metadata is not evidence**: a client discarding the
artifact may be discarding the only proof of what they were operating under, and
they should be told that rather than reassured by the row that remains.

---

#### Out of scope

- A médiathèque. Adequacy has document storage connected to every module with
  permission scopes; S27 is a register with an upload slot, not a DMS. The main
  scope-creep risk in this sprint.
- Parsing uploaded documents by default. Only the on-request analysis above.
- Scoring external documents.
- The billing and tier definitions themselves (S46). S27 implements the switch
  and the counter.
- Cookie-banner configuration history, pending the open question above.

---

#### Dashboard rollup

Per-document, per-language status surfaced as a client-facing summary:
*"Privacy Policy — in force (FR), outdated (EN), not available (NL)."*

**One thing to decide before building:** the moment a client sets NL as a
document language, every document reports "not available in NL", because the
templates do not exist until S59. Honest, and the point of the feature — but
alarming on day one and not actionable by the client. Options: show gaps only
for languages RECOSA can currently produce; or show them all and say plainly
which are RECOSA's gap rather than the client's. **The second is more honest
and needs wording care.**

---

---

### S34 — Chat retrieval quality — SCOPE LOCK

**Position:** before the beta gate (S40), no dependency on S39. The table
above lists S39 first on priority (D-67: cheapest before there are clients),
not because S34 needs infrastructure to ship — S34 is pure Python and Qdrant
query logic, and can land before, after or alongside S39.

**Why this is scope-locked and not just a roadmap line:** D-96 moved this
ahead of the beta gate on the strength of a three-part plan already sketched
in D-70 and the "what it should actually be" note above it, but neither
locks a mechanism. Three parts, **measured between each, next part built
only if the prior one leaves a gap** — the same discipline the roadmap note
already states, made concrete enough to build against.

---

#### Part 1 — Metadata filtering from the client profile

**Mechanism.** `pages/chat.py`'s `handle_prompt()` calls `retrieve()`
(`rag.py:665`) without a `regulations=` argument, so it defaults to `None`
and every regulation competes — the one caller D-70 deliberately left
unfiltered. Pass `selected_client.get("regulations") or []`. Nothing else
changes: `retrieve_from_qdrant()` already treats an empty or `None` list as
no filter (`if regulations:` guards the `FieldCondition` — confirmed against
the current source, not assumed), so a client with no regulations recorded
degrades to today's behaviour rather than returning nothing.

**What this fixes, and what it deliberately does not.** It stops a NIS2
chunk reaching a client with no NIS2 exposure at all — a GDPR-only client
asking about breach notification should never compete against Art. 23 NIS2
chunks it cannot possibly be subject to. **It does not resolve the two
measured failures.** Both came from clients plausibly subject to both
regulations in the question, where D-70 already judged the ambiguity real
and worth preserving rather than filtering away. Part 1 narrows the
candidate set to what the client is actually subject to; it does not decide
between two regulations the client is subject to at once. That is Part 2.

**Cost:** roughly the line D-70 already left as a stub. Cheapest of the
three, and the reason it is first.

**Refined during implementation, 18 September 2026.** The plain version
above (`selected_client.get("regulations")`, no further processing) would
have introduced two new regressions rather than only closing D-70's gap:

1. `obligations.py` already carries `REGULATION_PARENT = {"EPRIVACY":
   "GDPR"}`, with a comment explaining ePrivacy isn't client-selectable and
   rides along with GDPR so cookie obligations don't vanish from the
   dashboard. A filter built from `regulations` alone, without this
   mapping, would have made ePrivacy chunks unreachable in chat for every
   client — the exact problem `REGULATION_PARENT` already exists to
   prevent, one layer up. Reused, not duplicated.
2. Qdrant also holds `CONSUMER_RIGHTS` and `EAA` as fully ingested `core`
   regulations (`colab_rebuild_v2.py`), and neither is in
   `REGULATION_OPTIONS`, `REGULATION_LABELS`, or `REGULATION_PARENT` — no
   client profile has ever been able to select them. Decided on request:
   RECOSA launches covering three regulations, and Consumer Rights/EAA
   "might potentially be for later, or never." So this is not an
   absence-is-not-evidence case (D-60, D-73) — it is settled, and the
   filter excludes both outright, for every client, rather than always
   admitting them as an unfiltered previous draft of this scope lock had
   it. Before this fix, every chat answer was already silently competing
   against Accessibility Act and Consumer Rights Directive chunks nobody
   had decided RECOSA answers questions about.

Implemented in `pages/chat.py`: `chat_regulations` is computed once,
module-level, from `selected_client`'s regulations intersected with
`REGULATION_OPTIONS`, expanded with `REGULATION_PARENT`, falling back to
all three supported regulations (never to no filter) when a client has
none recorded — and passed to the existing `retrieve()` call.

---

#### Part 2 — Query decomposition for multi-regulation questions

**Mechanism, adopted:** a lightweight Mistral classification call, run
before retrieval, asking which of the client's *own* applicable regulations
(from Part 1's list, never regulations the client isn't subject to) are
plausibly relevant to the question — structured output, one call, cheap
relative to the answer generation call that follows it. Zero or one
regulation flagged: behaves exactly like Part 1. More than one: retrieve
separately per flagged regulation (Part 1's filter, called once per
regulation) and merge the chunks into one context, with a short instruction
appended to the answer prompt naming the regulations in play so
`answer_question()` addresses each rather than picking one.

*Rejected — decompose every question, always, for any client subject to
more than one regulation.* No classifier needed, but multiplies retrieval
calls by the client's regulation count on every question, most of which are
not ambiguous. Wasteful in the case that is not the problem.

*Rejected — keyword/regex classification.* Cheaper than an LLM call, and
wrong for exactly the failures this part exists to fix: *"Do I have to tell
anyone if we get hacked?"* contains no NIS2 vocabulary at all — the overlap
is semantic, not lexical. A keyword classifier would miss the case D-70
measured and pass the ones that were never ambiguous.

**Open, to resolve during build, not before:** whether the classification
call runs sequentially before retrieval (simplest, adds one round-trip's
latency to every question) or is folded into a single combined call.
Sequential first; only worth optimising if the added latency is measured as
a problem.

**Expected to close both of D-70's measured failures.** Both were a client
plausibly subject to two regulations at once, asked in language that fits
either — precisely what this decomposes.

---

#### Part 3 — Hybrid dense + BM25

**Mechanism, adopted:** an in-process sparse-text index (`rank_bm25` or
equivalent) built over the same chunk text already in Qdrant, queried
alongside the existing dense retrieval and fused client-side (reciprocal
rank fusion) before taking `top_k`. No change to the Qdrant collection or
the ingestion pipeline.

*Rejected — Qdrant-native hybrid (sparse + dense vectors in one collection).*
Requires a sparse vector field and full re-ingestion, which means the S3
manual PDF-to-Colab pipeline again, for a part explicitly scoped as helping
a *different* class of failure than the two measured — not proportionate
until Part 3 is known to be needed at all.

**Built only if Parts 1 and 2 leave a gap.** The roadmap note already
observes hybrid search "would not have fixed the two misses; helps a
different class" — exact tokens like `Art. 21(2)(d)` or `Annex III` that
embeddings blur. Neither measured failure was that shape. Kept as the third
tier specifically for whatever the wider query set below surfaces that
Parts 1–2 do not.

---

#### Out of scope

- **Self-RAG / Corrective RAG, Graph RAG, Agentic / Multi-Agent RAG.**
  Already surveyed and rejected in the roadmap note above D-70 — latency and
  spend for an unmeasured gain, a sprint on its own for an unmeasured
  benefit, and solving a team-scale research problem RECOSA does not have,
  respectively. Not reopened here.
- **Regulation-aware `top_k` allocation** (splitting slots across
  regulations by relevance rather than filtering or decomposing). This is
  the mechanism D-70 originally named and left for later, back when this
  sprint was S31/S35. D-96 brings the *sprint* forward; it does not adopt
  this *mechanism* — Parts 1–3 above are filtering, decomposition and
  hybrid search, not proportional allocation. Worth naming so the two are
  not conflated on the strength of the scheduling change alone.
- **Document generation's retrieval.** D-70's `regulations` filter there is
  unchanged; Parts 1–2 touch only the `pages/chat.py` call site.
- **Any change to what chunks exist or how they are tagged.** Ingestion
  (S3), chunking (S7) and the `parent_regulation` tag are inputs to this
  sprint, not in scope for it.

---

#### Verification

Re-run the D-70 diagnostic set (nine queries, four regulations) after each
part, not only at the end — the same "measure before the next" discipline
the roadmap note already commits to. Expected outcome: Part 1 alone should
not fix either of the two known failures (see above, by design); Part 2 is
expected to fix both. If it does, **Part 3 does not build against the known
failures** — it stays scoped for whatever a larger set turns up, ideally
real chat logs once there are beta clients asking real questions rather than
nine diagnostic ones.

**Measured, 18 September 2026.** Both predictions held.

- **Part 1 alone**, multi-regulation client (GDPR+NIS2+EU_AI_ACT, the
  common case): 7/9 clean, the same two D-70 failures survive unchanged —
  confirmed against the real `retrieve_from_qdrant()`, not a re-derivation.
  A GDPR-only client on the same nine queries correctly stops seeing
  NIS2/AI Act content at all, confirming the filter itself works.
- **Part 1 + Part 2**: 9/9 clean. Both known failures fixed. Confirmed twice
  — once against the raw retrieval layer directly, once live through the
  actual Chat page in the browser, both D-70 failure questions asked of the
  real `creagent` client. Both answers correctly addressed GDPR (72h,
  Belgian DPA) **and** NIS2 (CERT.be/CCB) in one response, citing sources
  from both regulations' core and supplementary content.
- **Part 3 not built.** Per the criterion above — no gap left to build it
  against.
- **Latency, measured, not yet acted on.** A decomposed answer took
  roughly 30–40 seconds end to end in the live test (classification call,
  four retrieval calls instead of two, then generation) against a few
  seconds for a non-decomposed one. This only affects the questions
  decomposition actually fires for — the seven non-ambiguous queries were
  unaffected — but it is a real, measured cost worth watching once there
  are enough real questions to know how often it fires in practice, not
  hypothetical the way it was when Part 2 was scoped.

**Refinement during Part 1 implementation, recorded above under Part 1**:
the filter also had to exclude `CONSUMER_RIGHTS` and `EAA` outright (a
product-scope decision — RECOSA launches covering three regulations, not
six) and reuse `obligations.py`'s existing `REGULATION_PARENT` mapping for
ePrivacy rather than duplicating it. Part 2's classifier candidate set is
built from the same `REGULATION_OPTIONS`-scoped list for consistency.

---

### S36 — Regulatory update → impact re-scoring — SCOPE LOCK — DELIVERED 21 SEPT

**Position at scope-lock time:** post-beta by the roadmap, but no
structural dependency on anything else unbuilt — it needed S27
(delivered) and nothing else. Pure data/logic work against tables that
already existed, same shape as S34. Moved ahead of the beta gate in the
21 September renumbering (D-100) and delivered the same day (D-101) —
see there for what shipped and the stamping bug it found and fixed.

**Why this is cheaper than the one-liner suggests.** Grounded against the
live schema and `tasks.py` rather than designed from scratch: most of what
S36 needs already exists, just not wired together.

- `document_template_versions` carries `source_revision` (int) **and**
  `status` (`in_force` / `draft` / `pending_translation` / `superseded`) —
  templates go through the same adoption lifecycle as client documents
  (S27). The current live revision for a doc_type + language is simply the
  `source_revision` of its `status='in_force'` row.
- `client_documents.source_revision` is already stamped at generation and
  carried through adoption and supersession (S27) — confirmed via the
  live schema, not assumed.
- `document_template_versions.materiality` already exists —
  `minor` / `recommended` / `required` — and D-01 already specified what
  each should do: *"minor = silent, recommended = in-app flag, required =
  flag + email."* Nothing currently reads this field for that purpose. S36
  is largely the sprint that finally does.
- `tasks.py` (S29, live) is a pull-based producer architecture: findings are
  computed fresh on every read, not stored, not cron-driven (D-78). Five
  producers are registered today (`obligation`, `translation`, `document`,
  `readiness`, `wording`). A sixth producer is a function plus one line in
  `PRODUCERS` — no scheduled job required.
- `regulatory_updates` (the S17 monitor's table) carries `regulations`
  (array of regulation codes) but **no link at all** to `doc_type` or to
  any template. This is the one real gap — confirmed by reading the live
  schema, not the roadmap's framing of it.

---

#### Part 1 — Detect: a new task-register producer

**Mechanism.** A new producer, `template_updates_available()`, joins each
client's `status='in_force'` `client_documents` rows against the current
`status='in_force'` `document_template_versions` row for the same
`doc_type` + `language`. Where the client's `source_revision` is lower,
emit a finding — same `_finding(producer, key, ...)` shape every other
producer already uses, `finding_key` = `source_revision:<client_id>:
<doc_type>:<language>`, matching the stability rule `tasks.py` already
states (nothing in the key may change while the finding is the same
thing).

**Severity: `OPEN`, gated by `materiality`.** `minor` produces no finding
at all (D-01: silent). `recommended` produces one at `OPEN`. `required`
produces one at `DUE` — a real deadline is arguable here since D-01 also
promises an email at this tier, which needs *some* date to hang off; the
simplest honest choice is the date the template version itself went
`in_force`, not an invented one.

*Rejected — `BLOCKING`.* Nothing is actually blocked by an older revision
existing; the document is still there, still legally issued, still what
the client operates under. `BLOCKING` is reserved for what
`readiness()` already uses it for — a register that cannot be produced at
all — and this is not that.

---

#### Part 2 — The "why": linking a finding back to what changed

**Not building the regulatory-monitor → template link now.** `regulatory_
updates.regulations` could in principle be cross-referenced against
`obligations.py`'s existing doc_type → regulation derivation
(`DOC_SCORING_OBLIGATIONS`) to suggest which templates a given regulatory
update might affect — but nothing requires this to make Part 1 work.
Part 1's finding fires on the `source_revision` comparison alone, whichever
process caused the bump.

**What ships instead:** the finding text stays generic — "a newer version
of this template is available" — pointing to `pages/compliance_record.py`,
where the client can regenerate. If a future admin workflow sets a
`document_template_versions.regulatory_update_id` when bumping a revision
(a nullable FK, not built here), the finding can use it to name what
changed, in the same computed, deterministic, no-LLM way S27's own
generated-to-generated change notes already work. That is a clean addition
later, not a blocker now.

*Rejected — building the link first.* Would mean new schema, and a new
step in an admin workflow that has run manually, without it, since S25.
The finding is useful without knowing why the revision moved; the why is
a nice-to-have, not the gate.

---

#### Part 3 — "Impact re-scoring": what it turns out not to mean

**Rejected — adjusting the gap/compliance score.** The roadmap's own
one-liner ("impact re-scoring") reads as if a stale revision should move a
client's score. It should not, and S60's own scope lock already states the
reason in general form: *"Findings must not feed the gap score... Mixing
register hygiene into document scoring re-creates the DOC_OBLIGATIONS /
DOC_SCORING_OBLIGATIONS conflation."* A document on an older
`source_revision` still satisfies its `DOC_SCORING_OBLIGATIONS` — the
underlying legal position has not necessarily changed just because newer
template text exists, and `materiality='minor'` exists specifically to
mark the common case where it has not. Scoring it down presumes
non-compliance that D-01's own materiality tiers were designed to avoid
presuming.

**What "impact re-scoring" actually turns out to mean, on this schema:**
respecting the `materiality` gating D-01 already specified and nothing
yet implements. Part 1 + the severity rule above is the whole of it. No
separate re-scoring mechanism is needed because none of the scoring model
needs to change — only what surfaces in the task register, and how loudly.

---

#### Out of scope

- Any change to `readiness()`, `DOC_SCORING_OBLIGATIONS`, or the gap
  score. See Part 3.
- The `regulatory_updates` → template link. See Part 2.
- A scheduled job. `tasks.py`'s producers are read-time, not cron-driven;
  this one is no different (D-78).
- Anything for S58 (annual compliance report) beyond what Part 1 already
  produces — S58 renders task-register findings, it does not need its own
  copy of this logic.

---

#### Verification

Exercise `template_updates_available()` against the live schema the same
way the other five producers are exercised: a client with an in-force
document whose `source_revision` is behind the current `in_force` template
version should produce exactly one finding, gated correctly by
`materiality`; a client already on the current revision should produce
none. Confirm `collect()`'s dedup-by-`finding_key` and `closures()`'s
producer-stops-means-closed behaviour both work unmodified — this producer
should need no changes to either.

---

### S45 — Freemium single-page scanner — SCOPE LOCK — INFRASTRUCTURE DELIVERED 22 SEPT

**Delivered same day as scope-locked (D-108): the standalone quiz and the
`gap_results` wiring below, both built and verified.** Still open, and not
part of what shipped: growing `PROFILE_QUESTIONS` toward the 32-question
calibration, and actually deploying `quiz/quiz_app.py` to a public host. The
design below is left as originally written.

**Position:** After beta, before S46. No dependency on S46 (billing) — S45
acquires leads and signups; monetising them is S46's separate job. Depends on
S37 (basic onboarding/signup) existing as the landing point for stage 2.

**Objective stated plainly, because it drives every choice below: acquisition,
not audit accuracy.** Adequacy and DPO Europe both use a public
micro-assessment to generate leads, not to deliver a real compliance finding —
that framing (confirmed with the user 22 Sept) settles the two open questions
the original one-line roadmap note left unresolved: how the public stage is
built, and whether it shares an engine with the in-product stage.

---

#### Two surfaces, deliberately disconnected

**Stage 1 — public quiz. Standalone, not routed through the gated app.**
`app.py` gates every page behind `is_logged_in()` before `st.navigation` even
builds (D-104's finding, made while building S41), so putting a public
marketing tool behind that gate means either punching a hole in the app's real
security boundary for a lead magnet, or building a small separate surface
purpose-built for the job. Chose the latter: 10 fixed multiple-choice
questions, a hardcoded point rubric, no LLM call, no document upload, no site
crawl, no database write until the visitor converts, result shown inline.
Concrete hosting (a static page on the marketing site, a minimal separate
Streamlit app, a small serverless function) is an implementation choice, not a
scope decision — none of it touches the gated app or `database.py`.

**Explicitly does not resolve D-104.** `pages/audit.py`'s anonymous audit flow
stays exactly as unreachable as D-104 found it. S45 does not attempt to fix or
repurpose that path — it builds a new, disconnected surface instead, because
the two flows want different things (audit.py's anonymous flow does a real
crawl and needs the S41/S43 anti-abuse machinery; S45's quiz is static and
needs none of it).

**Stage 2 — in-product assessment. Reuses the existing gap-assessment
engine** (`pages/gap.py`, `gap_assessment.py`) rather than a parallel
NIS2-only questionnaire. `run_gap_assessment`/`save_gap_assessment` already
score GDPR/NIS2/ePrivacy/AI Act from documents plus `PROFILE_QUESTIONS`; a
second, independent 32-question scoring system would duplicate the obligations
model this app has otherwise kept singular (S27's own register logic, the
append-only `doc_type` convention) and would never actually show a converted
visitor the real product — the thing that has to happen for the signup to be
worth anything past day one. `PROFILE_QUESTIONS` currently holds 9 entries;
growing it toward the roadmap note's "32 questions is what a credible NIS2
maturity assessment costs a user" calibration is stage 2's real build work,
not a new engine.

**Rejected — DPO Europe's gated-PDF pattern.** The original roadmap note
blended two competitors' models: Adequacy's ungated inline quiz, and DPO
Europe's 4-step AI Act checklist behind an email form that sends a PDF. Only
the first is adopted. An email wall on stage 1 directly contradicts the
"ungated, no email wall" note already in this log, and pulls in infrastructure
(email capture, PDF generation, S43-style domain verification against a
claimed email) that a pure lead-gen quiz doesn't need. If a gated,
emailed-PDF variant is wanted later, it is a separate, later decision — not
folded into S45.

---

#### The bridge between the two stages

**No data carried across automatically.** Stage 1's answers and score are not
persisted server-side and are not passed into stage 2 on signup. The CTA at
the end of the quiz is a plain link to signup (S37) — nothing more. Chosen
deliberately: building a bridge (query-param handoff, session token,
pre-filled stage-2 answers) is real engineering for a benefit that doesn't
matter much — the quiz's whole job is converting a visitor into a signup, not
accuracy or continuity, and a rough score is enough to do that. Revisit only
if conversion data later shows visitors dropping off because stage 2 re-asks
something they already answered.

---

#### The action-plan claim, checked against what exists

The roadmap note says stage 2 "populates the action plan." Checked directly:
`tasks.py` has six producers today (`obligations_due`,
`translations_outstanding`, `wording_missing`, `wording_too_short`,
`documents_outstanding`, `template_updates_available`, `inventory_gaps`) and
none of them reads gap-assessment results — a `gap_assessments` row's `gaps`
list lives only in that table and `pages/gap.py`'s own UI, never in the
dashboard's action-item register. **Stage 2's action-plan population is
therefore real, net-new work**: a seventh producer, `gap_findings` (or
similar), reading the client's latest `gap_assessments` row and emitting a
`_finding()` per `missing`/`partial` obligation, following the same shape
every other producer already uses (`producer:key` finding key, severity,
`collect()`/`closures()` handle dedup and history for free, per `tasks.py`'s
own docstring). Not a new mechanism — an obvious seventh instance of the
existing one, once someone reads the file closely enough to notice it wasn't
wired in already.

---

#### Out of scope

- Fixing `pages/audit.py`'s anonymous-flow reachability (D-104's open item —
  separate surface, separate decision).
- A gated/email-walled variant of the public quiz (DPO Europe's pattern,
  rejected above).
- Carrying stage-1 answers into stage 2 automatically.
- Scoring accuracy work on stage 1 beyond a plausible static rubric — it is a
  lead magnet, not a second obligations engine.
- Billing/tier gating of stage 2 (S46's job).

---

### S46 — Billing — SCOPE ADDITIONS (from S27)

S46 defines tiers, prices and enforcement. S27 ships the switches and the
counters, so that when S46 arrives the usage history already exists rather than
being guessed at retrospectively.

**Implement the meter with the feature, not with the billing.** A feature that
ships unmetered means pricing it later against invented volumes.

---

#### Metered in S27, priced in S46

**Uploaded-document analysis.** The "Analyse changes" button in S27 parses a
document the client uploaded and summarises what a human altered. It is an LLM
call against an arbitrary-length document — the most expensive per-invocation
feature in the product, and unlike translation it has no cheap fallback.

- `analysis_runs`: client, document version, tokens in/out, outcome, timestamp.
- Token usage logged through `database.log_token_usage` with a distinct
  feature name, alongside `chat` and `translate` (S26C).
- S27 implements the tier check as a switch; S46 decides where it sits.
- Candidate shape: unavailable on Starter, N runs per month on Professional,
  unmetered on Advisory. Not decided here.

**Document storage volume.** External and user-generated documents (S27) are
client-supplied files of arbitrary size, unlike generated documents which are
small and predictable.

- Track bytes stored per client, split by `origin`: generated, revised,
  external.
- The split matters for the pricing rule below.

**Translation.** Already logged as feature `translate` from S26C. No further
work; noted so S46 sees it.

---

#### Pricing rule: compliance is never behind a paywall

**Retained superseded versions are not a paid feature.**

An earlier model had old versions deleted by default with longer retention sold
as an option. That was reversed in S27, and the reason belongs here rather than
only there:

Historical versions of transparency notices are accountability evidence under
Art. 5(2). If they are what makes a client defensible, charging to keep them is
selling back the thing that makes them compliant, and deleting them by default
leaves a client worse off than if they had stored nothing in RECOSA at all.
A competitor would put that in a comparison table, and they would be right to.

The documents are also small. Generated compliance documents are kilobytes; the
storage cost of retaining every superseded version for five years across the
whole client base is not a line item worth defending.

**So the monetisation surface is:**

- retention **beyond** the compliance-relevant window
- **volume** of client-uploaded external documents, which is genuinely
  unbounded and genuinely costly
- the **analysis** feature, which is compute rather than compliance
- seats, clients, and the existing tier axes

**Not:** the client's ability to demonstrate what they published in 2024.

---

#### Consequence for tier design

Any feature gate proposed in S46 should be checked against one question: **does
withholding this make the client less compliant, or only less comfortable?**

Withholding convenience, automation, speed, analysis, seats and multi-client
workspaces is normal product tiering. Withholding evidence, retention of what
they have already adopted, or the ability to produce a document an obligation
requires is selling compliance back to them — and it undermines the positioning
that RECOSA produces compliance documents where competitors only manage them.

Worth recording as a decision when S46 is scoped.

---

### New sprints and scope notes

Registered after reviewing two competitors: `data-privacy-office.eu`
(DPO Europe GmbH — consultancy, fixed-price AI Act packages) and
`adequacy.app` (French SaaS, GDPR + AI Act + NIS2, enterprise and public
sector). Reference data at the end.

#### Scope notes on existing sprints

**S30 — DPIA — target the EDPB template.** Adequacy's 6.3.1 release (5 Aug
2026) added DPIA output conforming to the EDPB model. Match the published
template rather than inventing a structure: an auditor recognising the shape of
the document is worth more than a better-organised original.

**S45 — freemium scanner — two-stage funnel. Scope-locked 22 Sept 2026,
infrastructure delivered the same day — see D-108 and the full lock below.**
Started from Adequacy's public ungated 10-question NIS2 self-assessment
feeding a 32-question in-product maturity questionnaire, and DPO Europe's
gated 4-step AI Act checklist emailing a PDF. The lock adopts only the first:
a standalone public quiz (`quiz/quiz_app.py`, acquisition, not audit
accuracy) feeding the *existing* gap-assessment engine in-product via a fixed
`gap_results` wiring bug, not a parallel questionnaire — DPO's email-gated
PDF pattern is explicitly rejected. **Still open: growing `PROFILE_QUESTIONS`
toward the calibration below, and actually deploying the quiz publicly.**
**Calibration kept from the original note: 32 questions is what a credible
NIS2 maturity assessment costs a user** — if the RECOSA set produces
materially fewer, check for thinness.

**Vendor/supply-chain risk register (unscheduled) — extend to AI tools.** DPO
Europe sells a "vendor and external AI tools compliance checklist" as a
deliverable. The same register serves NIS2 Art. 21 supply-chain security and
AI Act deployer duties over third-party AI. Builds on the S24 criticality field
plus S56.

#### S26B — renumbered to S60

Registered mid-session as a sub-sprint, then renumbered. The letter suffix
means work running adjacent in time to its parent — S26A ran immediately after
S26, before anything else. Consistency checks run after the S40 beta gate, so a
suffix would have read as a scheduling error rather than a subject grouping.
See section 6.

#### S57 — AI deployer document pack

**Priority:** immediately after S28. **Tier:** 1 to low 2.

DPO Europe's Deployer track lists what an SME using third-party AI actually
needs. S28 covers the transparency notice; these are the next two.

- **Acceptable Use Policy (AI)** — permitted and prohibited uses, data that
  must not be entered into third-party models, approval route for new tools,
  consequences of breach. EN + FR.
- **Human Oversight Policy** — who oversees which system, competence
  requirement, escalation protocol, override authority, review cadence.

Neither competitor generates these: Adequacy has no document library, and DPO
Europe charges €9,900 for a manual pack containing them.

#### S55 — Skills matrix and training register

**Priority:** high value-to-cost. Pre-beta if S40 allows. **Cost:** low —
two tables, one form, two documents, no engine.

Informational only; RECOSA does not deliver training. It produces the evidence
a regulator asks for.

Scope: `employees` and `training_records` tables with RLS on both INSERT and
SELECT; a matrix view of employees against regulations showing current /
expiring / absent against required-competence definitions held in Postgres per
the S24 reference-data decision; a training plan document and an attendance
attestation, both Tier 1; a content-free staleness nudge per the Brevo
constraint.

Out of scope: delivering or hosting training; LMS integration; and any claim
that a filled matrix satisfies the obligation. **The output is evidence of a
plan, not evidence of competence** — a client who confuses the two is worse off
than one with no matrix.

Anchors: AI Act Art. 4 (in force since 2 Feb 2025, binds Providers *and*
Deployers, requires demonstrable completion); NIS2 Art. 20(2) (management
bodies must follow training); GDPR Art. 39(1)(b), Art. 32 and Art. 5(2).

Both competitors have shipped a training module — Adequacy's "Plan de
formation RGPD" is marked NEW, DPO Europe sells AI literacy training as a line
item. Two independent signals that training-and-evidence is a real surface.

#### S56 — AI Act system inventory (three-layer)

**Priority:** post-beta, ahead of CRA.

Adequacy separates three entities that are easy to collapse: **use cases**,
the **SIA register** (deployed systems) and the **model repository**. DPO
Europe independently determines role per system and per legal entity.

- `ai_models` — model or service used or trained.
- `ai_systems` — a deployed system built on one or more models.
- `ai_use_cases` — a business use of a system. **Risk classification and role
  attach here**, not to the model.
- Role per use case: Provider / Deployer / Importer / Distributor. One client
  routinely holds several at once.
- Art. 25 substantial-modification flag — a Deployer who materially modifies a
  system becomes a Provider.
- Deployer intake asks only what a Deployer can answer; technical attributes
  inherit from the provider's documentation rather than being demanded of an
  SME deploying a third-party chatbot.

Out of scope: Provider-track conformity assessment, Annex IV technical
documentation, CE marking, bias and fairness auditing.

Rationale: one model underlies many systems; one system serves many use cases.
Flattening produces wrong classifications the moment a client uses one vendor
model for two purposes with different risk profiles. Arrived at independently
by both competitors, and not the obvious model.

#### S58 — Annual compliance report ("Bilan")

**Priority:** post-beta, near S43. **Depends on:** S27, S21.

Period-bounded, board-facing: obligations in force during the period, documents
adopted or superseded, incidents, training completed (S55), open actions,
regulatory changes affecting the client (S36). Rendered through the existing
template engine plus `document_xlsx.py`, stamped and registered like any other
document. S27 gives the auditor a register; this gives management a narrative,
and management-level accountability is an explicit NIS2 duty.

#### S59 — Customer accounts and subscription history — SCOPE LOCK, 9 Nov

*Registered as S70, made S59 the same day (D-152).*

*From the back office review (D-150, points 1–3). Decisions with the user
on 9 Nov (D-151); the rest proposed here, open to correction before build.*

**The problem.** The plan (`subscription_tier`), the status
(`subscription_status`) and the trial end live on `profiles` — on a person.
A company has no plan of its own: the gates read the plan of whoever owns
it (`tier_gates.client_limit_reached`, `doc_theme.owner_tier`, the Advisory
and Enterprise checks in `app.py`, `documents.py`, `group.py`). So an
invited colleague shows "Free account" in a subscribed company, nothing
records when a plan started or ended, and there is no contract contact.

**The model.**
- **`accounts`** — the customer, i.e. the contracting party: `name`, `plan`,
  `status` (registered, trial, active, expired — today's vocabulary, plus
  `cancelled`), `trial_ends_at`, the **contract contact** typed in by an admin
  (name, email, phone; optionally linked to a user), a **billing email**,
  VAT number, notes, `owner_user_id` (the person who manages it in the app),
  `created_at`. `plan` and `status` are the current values, kept in step with
  the history by the same function that writes it.
- **`clients.account_id`** — every company belongs to exactly one account.
  Starter and Professional: one company. **Advisory: the consultant's account
  holds all their client companies** (decided 9 Nov — the consultant pays, as
  today). **Enterprise: the account holds the group's companies** (one
  contract for the group and its divisions; `client_groups` gets `account_id`).
- **`account_periods`** — the history: `account_id`, `plan`, `status`,
  `starts_at`, `ends_at` (null for the current one), `trial_ends_at` when a
  trial, `note` (why: "upgraded on request", "trial extended 7 days"),
  `changed_by`, `created_at`. Every change closes the current period and opens
  the next, so "trial → Professional → Enterprise → back to Professional"
  reads as four dated rows. Append-only, like the audit trail. Changes take
  effect when made; a change dated in the future (a downgrade at the end of
  a paid period) comes with Stripe (S46).
- **People.** A person belongs to an account through its companies: the owner,
  and members via `workspace_members` / `group_members` (unchanged). The plan
  fields on `profiles` stop being read; they stay in the table until S59 is
  verified, then are dropped in a later migration.
- **Sign-up and the free checks.** A self sign-up creates its account at once
  (status `registered`, no company yet), named after the email's domain until
  the company is set up; starting the trial acts on the account. **One trial
  per account**, not per person: an invited colleague can't start another.
  An invited person creates no account.

**What changes in the app.**
- One reader, `account_for_client(client_id)` (cached per run), replaces every
  "the owner's profile" read: plan gates, branding (Professional and up),
  Advisory and Enterprise menus, the sidebar trial countdown, the limited
  "free account" view (which then follows the account of the active company,
  so a colleague in a subscribed company is never limited).
- Profile page: shows the account's plan and status; only the account's
  owner sees "upgrade" and the trial.
- The free check → sign-up → trial funnel (S49, S55) keeps working; it is
  re-tested end to end.

**Back office.**
- **Companies** page (new, the main page for customers): one row per account
  — name, plan, status, trial end, customer since, companies, users, contract
  contact. Detail: the history as a timeline, the companies, the users and
  their roles, the contact; actions: change plan, set status, extend the trial
  (a dated period with a note), edit the contact and billing details, notes.
- **Users** page kept for managing people: their account and companies with
  roles, invitation state, last sign-in; the plan and status columns come from
  the account and are shown read-only there (changed on Companies).
- Dashboard counts trials and customers by account.
- The row menu and sortable tables (review points 4–6) are the next piece of
  work; S59 uses plain tables so it doesn't wait for them.

**Migration.** No real customers yet (9 Nov: six accounts, all RECOSA's own
tests; no groups; no plan history). One account per person who owns
companies, holding those companies; one per remaining self sign-up; invited
people get none. Each account starts with one period from its current plan
and status, `starts_at` = the person's `created_at`. RLS: an account is
readable by its owner and by members of its companies (read-only), written
only through the service role (back office and the sign-up/trial functions).

**Not in S59:** payments, invoices, seats and per-seat prices (S46); future-
dated changes; deleting an account (S70, GDPR deletion).

**Estimate:** about two days, including the end-to-end re-test of sign-up,
trial, invitation and the plan gates.

#### S63 — Localization (was Dutch language support) — SCOPE NOTE, 6 Nov

*Rescoped with the user (D-148). The note it replaces, written as "S59 —
Dutch (NL) language support", is folded in below.*

**The problem is wider than Dutch.** RECOSA serves Belgium and France today.
Opening Benelux means the Netherlands and Luxembourg, and every country
added brings its own languages, regulators, law and sources. Adequacy
supports seven interface languages including Dutch; a Flemish SME will not
adopt a French-and-English tool, and Dutch is more commercially relevant in
Belgium than the sovereignty claim.

**A language is per country, not global.** Today templates, inserts and
labels are keyed by language alone (`en`, `fr`, `nl`, `de`), and one French
template serves Belgium and France, with the country's facts (authority,
CSIRT, ePrivacy rules) merged in from the `jurisdiction` vocabulary (D-83,
`resolve_jurisdictions`). That breaks as soon as wording itself differs by
country:
- **nl-BE vs nl-NL**: different legal vocabulary and institutions (GBA vs
  Autoriteit Persoonsgegevens, KBO vs KvK, ondernemingsnummer vs
  KvK-nummer), different references to national law, different register;
- **fr-BE vs fr-FR** (and fr-LU): APD vs CNIL, BCE vs SIREN/SIRET, Belgian
  vs French terms for the same legal notion;
- **de-BE vs de-LU** (and de-DE if ever): the German-speaking Community of
  Belgium vs Luxembourg;
- Luxembourg alone has three official languages (lb, fr, de), and its
  business documents are mostly French or German.

So the unit becomes the **locale** (language + country, e.g. `nl-BE`), on
three axes that must stay separate:
1. **Interface language** — what the person reads (per user; a Brussels
   company may have a French- and a Dutch-speaking user);
2. **Document locale** — what each document is written in (per company:
   `document_languages` becomes a list of locales);
3. **Jurisdiction** — whose law and authorities apply (per company and per
   market served, as today).
A document's locale and its jurisdiction usually match (nl-BE, Belgian law)
but need not (an English document for a Belgian company).

**Fallback rule, to decide in the scope lock.** For interface text, a
fallback (nl-NL → nl-BE → en) is acceptable. For legal text it is not by
default: a Dutch template written for the Netherlands must not silently
serve a Belgian company. Each template is authored for a locale, or
explicitly marked as valid for several ("same text for nl-BE and nl-NL"),
never inferred. Generation fails rather than borrow across countries, the
same principle as D-83's "failing at generation is better than emitting a
placeholder".

**What it touches** (why this is more than translation): template_versions
and inserts keyed by locale; `reference_values` labels (`label_nl` etc. are
per language today); the obligations catalogue's national references; the
interface strings (not yet extracted — Streamlit text is inline); the free
check (quiz) and its emails; the email templates (Brevo, Supabase); dates
and number formats; recosa.eu. Existing data needs a migration: today's
`fr` templates become `fr-BE` + `fr-FR` (shared or split), `nl` becomes
`nl-BE`.

**Per-country checklist — every country added goes through it** (stored
with the country, so it is visible what is done for each):
1. **Languages** — official and business languages; the locales offered for
   documents and for the interface.
2. **Regulators** — GDPR supervisory authority; NIS2 competent authority and
   CSIRT; AI Act market-surveillance authority and notifying authority; any
   sector regulator that matters (finance, health, telecom). Contact and
   notification channels, verified against the authority's own pages (the
   "VERIFY BEFORE BETA" rule of D-83).
3. **Law** — national GDPR implementing act; NIS2 transposition (law,
   entry into force, entity registration duty and deadline); national AI Act
   designations; ePrivacy / cookie rules (the jurisdiction vocabulary);
   retention periods set by national law (employment, accounting, tax).
4. **Breach notification** — the authority's form or portal, deadlines,
   language of filing (S53's channels per jurisdiction).
5. **Local sources of information** — authority news and guidance pages,
   official journal, national CERT advisories, for regulatory monitoring.
6. **Company data** — the business registry and its lookup (S48: CBE for
   Belgium, SIRENE for France; KvK for the Netherlands, RCS/LBR for
   Luxembourg), number format and validation, legal forms.
7. **Templates and wording** — which documents exist in which locale,
   reviewed by a qualified local lawyer before release; inserts (S30)
   translated and reviewed.
8. **Interface and emails** — translated strings, the free check and its
   result emails, the authentication emails, support replies.
9. **Commercial** — currency, VAT, prices, Terms and Privacy Policy of
   RECOSA for that country, the website pages and the sign-up flow.
10. **Support** — the languages support is offered in.

**Cost grows with every template shipped** (kept from the old note). Keep
templates locale-parallel — same block IDs, merge fields and materiality —
so a new locale is translation and review, not re-derivation. Estimate
against the existing template output before committing to a date, and
consider a first slice: the locale model and the checklist, then nl-BE for
Tier 1 documents, then the Netherlands. `reference_values` already carries
`label_nl` / `label_de` / `note_nl` / `note_de`, and `inventory.py`'s
`LANGUAGES` declares four; only the seeder is behind — those columns are per
language and will need a locale dimension where wording differs.

**Not in S63:** monitoring and competitive tracking as a product (Evidara,
D-148); new regulations.

#### S54 — Competitive monitoring

**Closed 6 Nov 2026 (S58, D-148): not built in RECOSA.** It became Evidara,
a separate SaaS tool in development. The note below is kept for the record.

**Priority:** low. Not beta-blocking.

Regulatory and marketing monitoring exist; competitive does not.

Scope: competitor source table (name, URL, page type, cadence, last-seen hash);
change detection with the diff summarised rather than the page. Initial
sources: `adequacy.app` homepage, `/adequacy-ai-act`, `/adds-on/adequacy-nis2`
and blog (release notes appear there); `data-privacy-office.eu`
`/compliance-automation-tools/` (Agentic DPO and OS4DPO listed as coming soon)
and `/services/ai-compliance-services/` (prices published, will move);
ComplyOne and Kalipso, sources TBC. Admin back-office only; no client-facing
output; no email unless a pricing page changes. Nothing behind a login, and no
competitor content in RECOSA output.

**Already merged with monitoring sources, not a separate sprint.** Adding a
third monitoring type to the current duplicate `pages_admin/` modules would
have made the tangle worse — this and monitoring sources ship as one
consolidation sprint instead (see the 10 September renumbering table:
S49 + S54 → S51, itself now renumbered to S54 above).

#### Task register — unnumbered, needs a number

Audit infrastructure, pairs with the S21 audit trail and the S27 document
register.

Unresolved work is currently surfaced where it is found and nowhere else:
`readiness()` gaps, outstanding `[[ TO COMPLETE ]]` placeholders, S26B
consistency findings, vendor DPA gaps, and now translation review. A client
cannot see everything outstanding in one place, and an auditor cannot see that
a gap was found on one date and closed on another.

S26C writes into it rather than inventing a translation-specific mechanism, and
S60 is given the same instruction. Until it exists, translation review has
nowhere to land beyond a column in the activity summary.

S27 adds two more producers: documents whose template source revision has moved
on, and uploaded revisions that need a client-written change note.

---

### S47 — Advisory multi-client workspace — SCOPE LOCK

**Found, not designed.** Discovered 18 September 2026 when the very first
multi-client account ever to exist in production (`creagent`, given four
clients for tier testing this session — see D-99's own trigger fix, found
the same way) hit a live `PGRST116` error on Risk Assessments. Advisory —
the tier RECOSA already sells as "manage more than one client from this
account" — has never actually worked correctly on most of the app, because
no account had ever had more than one client to expose it.

**Position:** stays post-beta as already scheduled. Considered moving it
forward the way D-96 moved S34, on the same "live client-facing gap"
reasoning — but rejected: no real Advisory client exists yet, Advisory
assignment is admin-only and deliberate (D-91), and billing (S46, which is
what would actually put a paying Advisory client in front of this) is
itself post-beta. The exposure window before beta is test accounts only.
Revisit if an admin manually upgrades a real client to Advisory with more
than one company before S46 ships.

**Shipped the same day anyway.** The position call above was correct and
is left as written — nothing about *when this needed to happen* changed.
What changed is that it stopped being scheduled work the moment it was a
live, reproducible error rather than a documented gap: once found, the
fix was small, well-scoped, and there was no reason to sit on a known
crash. This is the one sprint in this log delivered ahead of its own
recorded position, and it is written down as exactly that rather than
quietly reordered after the fact.

#### What's actually broken, checked page by page rather than assumed

**Correctly multi-client-aware already:** `chat.py`, `profile.py`,
`documents.py`, `gap.py`, `audit.py`, `inventory.py`. Three different
patterns between them, described below — none of the six is wrong, but
they don't agree with each other.

**Crashes or silently returns an empty profile for any account with 2+
clients (6 pages):** `risk.py`, `wording.py`, `wording_page.py`,
`dashboard.py`, `obligations.py`, `compliance_record.py`. All six carry
the same query: `.table("clients").select("*").eq("user_id",
user_id).single()`. `.single()` demands exactly one row; the first account
ever to have more than one broke it immediately. `risk.py` and the two
`wording*.py` pages show the raw PostgREST error to the client.
`dashboard.py` and `obligations.py` catch it into a bare `client = {}`
with no error at all — `dashboard.py` then tells the client to "complete
your company profile," which is actively wrong for someone who has
completed four.

**Silently operates on the wrong client, no error, no warning (2 pages):**
`support.py` and `activity.py`. Both use `clients[0]` with no selector at
all. A support ticket or an activity-log view from an Advisory account
reflects whichever client happens to sort first — never told, easy to
never notice. `activity.py`'s own comment says *"Single-owner model until
S38 (Advisory multi-client workspace) — one client per user"* — S38 meant
Audit rate-limiting as of 18 September (it means Multi-user for
Professional again after the 21 September renumbering); that comment is
using pre-10-September numbering and was never revisited when the
renumbering landed. The sprint it names itself as waiting for is this one.

---

#### The three existing patterns, and why to converge on one

- **Local, page-scoped selector** (`gap.py`, `documents.py`): an
  `st.selectbox("Select client", ...)` that lives entirely on that page.
  Works for that page. Does not persist — choosing Vantora Cloud on Gap
  Assessment has no effect on what Risk Assessments or Dashboard show next,
  so two pages can disagree about which company is "active" in the same
  session.
- **Global, refuse-to-guess** (`inventory.py`): reads
  `st.session_state.get("selected_client")` — set by Chat's own picker —
  and if it's unset with more than one client on the account, stops with a
  warning rather than guessing. Safer than the six broken pages, but the
  warning has nowhere on the page for the client to actually act on it; they
  have to leave and find Chat's selector.
- **No pattern at all** (the six broken pages, plus `support.py` and
  `activity.py`): described above.

**Adopted: one shared helper, `active_client.py`, combining the safe half
of each.** New module, Streamlit-dependent UI logic rather than a pure
data read — sits alongside `tier_gates.py`, not in `cached_reads.py`,
which stays pure-fetch by design.

```python
def get_active_client(user_id: str) -> dict | None:
    """The client this page should operate on. Returns None after already
    calling st.stop() - the caller does not need its own stop handling.

    0 clients: tells the user to create one, stops.
    1 client: returns it directly, no UI shown - the Starter/Professional
      case, where the user IS the company and asking would be friction over
      a choice that does not exist.
    2+ clients, st.session_state.selected_client already set: returns it.
    2+ clients, nothing selected yet: renders "Select client" inline (the
      gap.py/documents.py shape) right on the page rather than pointing
      elsewhere, AND writes the choice into st.session_state.selected_client
      so it carries into every other page for the rest of the session, not
      just this one.
    """
```

This is a synthesis, not a new invention: `gap.py`/`documents.py` already
proved the inline-selector UX works; `inventory.py` already proved
refusing to guess is the right safety property. Neither alone was
complete — the first doesn't persist, the second has no way to act on its
own warning.

---

#### Part 1 — Fix the six pages that crash or go silently blank

Replace the `.table("clients")...single()` block in `risk.py`,
`wording.py`, `wording_page.py`, `dashboard.py`, `obligations.py`,
`compliance_record.py` with `get_active_client(user_id)`. Six near-
identical deletions, six one-line replacements. No behavioural change for
any single-client account — `get_active_client` returns immediately with
no UI in that case, exactly like today.

#### Part 2 — Fix the two silent wrong-client pages

Replace the `clients[0]` line in `support.py` and `activity.py` with
`get_active_client(user_id)`, and remove the stale "until S38" comment in
`activity.py` — the sprint it was waiting for is this one, shipping now,
under its current number. Worth calling out as higher severity than Part 1
in spirit despite shipping alongside it: wrong data with no error is worse
than a visible crash.

#### Part 3 — Bring the two already-working local selectors in line

`gap.py` and `documents.py` work correctly today but don't write to
`st.session_state.selected_client`, so a choice made there doesn't carry
over anywhere else — the mirror-image inconsistency from Parts 1–2.
Switch both to `get_active_client(user_id)` too, so all eight-plus pages
share one behaviour and one persisted selection instead of three
disagreeing ones.

---

#### Out of scope

- **A permanent, always-visible client switcher** rendered above or
  beside the page navigation. Blocked by the same constraint already
  confirmed this session: `st.navigation`'s auto-generated menu always
  renders first in the sidebar, and nothing can be placed above it.
  `get_active_client()`'s inline, appears-once-per-session selector is the
  workaround available within that constraint. A persistent switcher is a
  real UX project of its own, not something this bug fix should absorb.
- **S51** (Enterprise multi-seat/multi-division) — a different axis
  entirely, multiple *users* on one workspace rather than one user with
  multiple clients. Not touched here.
- **Any change to `load_clients()`, `create_client_record()`, or the
  tier-gating already built** (D-90 to D-96) — this is purely about which
  client a page reads once it has one, not how many a tier is allowed to
  have or how upgrading/downgrading works.

---

#### Verification

Exercise all eight affected pages against the `creagent` Advisory account
(four real clients, already live) two ways: with no selection made yet
this session — confirm the inline selector appears rather than a crash,
a silent blank, or silently wrong data — and with a selection already made
on one page — confirm every other page reflects it without asking again.
Re-check a single-client account afterward (any Professional account) to
confirm none of Parts 1–3 add a selector or any visible change to the
common case.

**Measured, 18 September 2026.** One page turned out not to need fixing
at all: `wording_page.py` was never registered in `app.py`'s navigation —
an orphaned duplicate of `wording.py`, unreachable, deleted rather than
patched. Seven pages actually changed, not eight.

Six of the seven confirmed live, error-free, correctly scoped to the
persisted client selection, with no code path left unexercised: Risk
Assessments (the page that reported the original crash — confirmed clean),
Dashboard, Obligations, Compliance Record, Incident wording, Activity Log.
The already-resolved-selection branch of `get_active_client()` — the one
carrying all the actual risk, since it replaced six near-identical broken
queries — is exhausted by this set. The ask-inline branch was seen
rendering correctly once during this session's own testing (a fresh
login, landing on Risk Assessments before anything else had picked a
client, produced a real "Select client" dropdown on the page), but
switching clients through it via browser automation was unreliable enough
— a known BaseWeb-combobox precision issue this session hit repeatedly
elsewhere, not specific to this code — that it was left for a human to
confirm rather than forced. **Confirmed by hand, same day: switching
clients works and feels smooth.** Both branches are now genuinely
verified, not just the one automation could reach cleanly.

---

### S48 — Onboarding auto-detection — SCOPE LOCK — DELIVERED 1 OCT

**Delivered as scoped, plus two additions agreed in review: D-112.** The
design below is left as originally written.

*Scope-locked 30 September 2026, with the user. Started ahead of its
After-beta position by request, like S41–S45; S39 and S40 remain the
beta gate.*

**Objective.** A new client should type as little as possible. S37 asks for
name, sector, country, size and regulations, and nothing is detected. S48
adds a detection layer that *suggests*; the user confirms.

**Three signals** (all three, confirmed with the user):

1. **Company registry**, from a company number. Prefills legal name,
   address, legal form, NACE activity code (mapped to RECOSA's sector list)
   and, where the registry has it, the website — which then feeds the
   other two signals.
   - **France:** `recherche-entreprises.api.gouv.fr`, official, free, no key.
   - **Belgium:** third-party **CBEAPI** (cbeapi.be, by Retinens) free tier,
     API key from a free account, commercial use allowed. **Chosen as a
     proof of value, not the end state:** the user intends to move to the
     official BCE/KBO web service (€50 per 2,000 lookups) once the UX is
     proven. Built behind a per-source adapter so that move is a new
     adapter plus a setting. Only the company number (public data) is
     sent. *Rejected:* scraping KBO Public Search (a human-facing page:
     brittle, likely against its terms); the monthly open-data CSV import
     (free and official, but a bulk import of every Belgian company to
     prove a UX point).
   - **NL, LU:** not in S48 (paid registries, no current clients there).
2. **Website scan.** Script sources, iframes and embedded third-party
   domains on the homepage, matched against `vendor_domain_patterns`
   (S24's fingerprints, unused until now). Also reads the Google Tag
   Manager container, which is public, because tags injected by GTM are
   otherwise invisible to a static fetch. JavaScript-set cookies stay out
   of reach; cookie-name fingerprints will rarely match and that is
   accepted.
3. **DNS.** MX and SPF records reveal the email provider and mail-sending
   services (Microsoft 365, Google Workspace, Brevo, HubSpot, …). New
   match types `mx` and `spf_include` in `vendor_domain_patterns`. New
   dependency: `dnspython`.

**Placement** (confirmed): onboarding gets optional *company number* and
*website* fields; the Systems page gets a *Scan my website* button to
re-run detection any time, since sites change and existing clients
should benefit too.

**Results** (confirmed): **suggest, user confirms.** Each detected vendor
is shown with its evidence ("script from js.stripe.com", "MX record
points to outlook.com"). Nothing is written until the user ticks it;
ticked vendors go through the existing `seed_from_catalogue`, activities
included. Third-party domains found but not in the catalogue are listed
separately as *other services found* rather than dropped — for manual
add, and as a guide to which vendors to add to the catalogue next.

**Out of scope, deliberately.**
- *NIS2 applicability from NACE code + size.* The registry data makes it
  tempting, but it is a legal judgement; a later, reviewed item, not a
  side effect of onboarding.
- *Auto-adding anything* without the user's confirmation.
- *Domain verification before scanning.* S43 gates the free public audit;
  here the user is authenticated, scans a public homepage, and results
  only reach their own client's inventory. An Advisory account scanning
  its clients' sites (not its own domain) is the normal case.

**Build order.** (1) detection engine as a pure module, no Streamlit
(website + DNS + matching), (2) registry adapters (FR, BE), (3) UI:
onboarding and Systems page, (4) extra fingerprints for the catalogue's
vendors that have none.

---

### S60 and S61 — post-beta sprints

Both were briefly registered as sub-sprints of S26 and renumbered. The letter
suffix means work running adjacent in time to its parent (S26A ran immediately
after S26, before anything else). These run after the S40 beta gate, so a
suffix would have read as a scheduling error rather than a subject grouping.

---

### S60 — RoPA consistency checks

**Priority:** post-beta. Small.
**Depends on:** S26 (RoPA schema), **S26C** (structured retention and the
`retention_basis` vocabulary — several rules below are only checkable because
those fields stopped being free text). Do not schedule ahead of S26C on the
strength of the number alone.

#### Why

Adequacy sells "contrôle de cohérence" in its entry tier, described for
mid-market as the software identifying non-compliance points inside each
processing record. It is validation over structured register data, which now
exists here.

It is also the cheapest credible answer to "how do I know my register is any
good" — the question an SME cannot answer for itself, and the reason a client
pays for a compliance tool rather than a template pack.

#### Scope

A pure function over a processing activity row returning a list of findings,
each with a severity (`error` / `warning` / `info`), a message, and the
field(s) implicated. Rules encoded as executable checks in the
`catalogue_principles` pattern, not prose.

Candidate rules:

- special-category flag set with no Art. 9(2) condition selected
- Art. 9(2) condition selected with no special category flagged
- third-country transfer with no Art. 46 safeguard named
- retention absent, or still recorded as free text where structured fields
  exist (S26C leaves these deliberately un-backfilled, D-48 — this rule is how
  a client finds them)
- archive phase recorded with no basis (the DB constraint catches new writes;
  this catches anything written by another path)
- legal basis `consent` on an activity whose data subjects are employees
- legal basis `legitimate_interests` with no balancing test recorded
- processor-role activity with no counterparty row in `activity_counterparties`
- counterparty marked processor with no DPA recorded against the system
  (`dpa_status`) — available once S27 lands
- retention marked statutory with a period the client set by hand and no
  statutory basis code

Surfaced on the activity detail form and aggregated on the RoPA page. Findings
are advisory.

#### Out of scope

- Auto-remediation.
- Any LLM. These are deterministic rules; that is the point.
- **Scoring impact.** Findings must not feed the gap score. Mixing register
  hygiene into document scoring re-creates the `DOC_OBLIGATIONS` /
  `DOC_SCORING_OBLIGATIONS` conflation, where "which obligations should I check
  when reviewing this" and "which obligations does this satisfy" were treated
  as the same question and complete documents scored as partial.

#### Rationale

The S24 retention self-check caught three Microsoft 365 activities minutes
after being written. Same pattern, wider surface, and the S26C seed self-check
repeated the result — encoding a rule as an executable constraint catches
violations at the moment of authoring rather than at audit.

#### Where the findings should land

The task register (unnumbered, see the session log). Until it exists, findings
surface only where they are computed, and an auditor cannot see that a gap was
found on one date and closed on another. S60 should write into it rather than
inventing a second mechanism — the same instruction given to S26C for
translation review.

---

### S61 — Cookie Policy purpose granularity

**Priority:** post-beta, with a caveat below.
**Depends on:** S26C (the i18n pattern this extends).

#### The problem

`systems.purpose` is one free-text field per system, rendered into the Cookie
Policy against each vendor. The unit that matters legally is not the vendor —
it is the cookie, or at least the vendor-purpose pair.

A single vendor routinely serves several distinct purposes. Google is the
obvious case: analytics, advertising, personalisation and fraud prevention from
one company. Art. 5(3) ePrivacy requires clear and comprehensive information
about the purposes of the storage or access, and consent must be specific and
informed under Art. 4(11) GDPR. Bundling distinct purposes under one label does
not produce valid consent.

The current schema can only describe a vendor as doing one thing. That is true
regardless of language.

#### Relationship to S26C

Two problems were conflated during S26C and should not be again:

1. **Language** — one string rendered into every language. Solved by the i18n
   pattern; `purpose_i18n` and `translation_status` are already on `systems`,
   and `template_store._load_vendor_rows()` already reads them.
2. **Granularity** — the entity is wrong. Not solved, and not solvable by
   translating a field that describes the wrong thing.

Same shape as D-49 (retention has two phases, not one period) and S56 (one
model, many systems, many use cases), arrived at from a third direction. **When
a field cannot hold two true answers, the entity is usually wrong.**

#### Scope

- A `system_purposes` child of `systems`: purpose category code (the existing
  vendor category vocabulary), per-language description, and the cookie names
  or identifiers it covers where known.
- Cookie Policy renders one row per vendor-purpose pair rather than per vendor.
- Migration path from the existing single `purpose` / `purpose_i18n`, which
  becomes the first row.
- The input path is the open question — see below.

#### The input path is unresolved

The Systems tab uses `st.data_editor`, chosen because every field is scalar and
the task is confirmation rather than authoring. A repeating child table is not
a scalar, and `st.data_editor` has no place to review a per-language draft —
the same constraint that put activities on list-plus-detail in the first place.

S61 therefore probably needs a detail form for systems, which is a UX change
beyond the schema work. Scope that before building, not during.

#### Caveat on deferring past beta

Defensible, **provided the free-text purpose stays in place**. It was proposed
during S26C that `purpose` be dropped from the Cookie Policy vendor table in
favour of the coded category, on the grounds that the category renders
correctly in every language. That would be a downgrade: "Analytics" against
Google Ireland Limited is arguably too coarse to inform the consent the policy
is asking for, and the free text is what carries the legal weight.

The residual risk while deferred: a Cookie Policy is **published**. Unlike a
register, which sits in a drawer until an auditor asks, it is the document a
supervisory authority can read without contacting the client. A beta client who
publishes one is publishing a document with a known granularity weakness under
RECOSA's name.

Mitigated by the fact that most SME cookie setups have one purpose per vendor,
and by the free text remaining available for clients who want to be specific.
It is Google specifically that breaks the model.

---

### S62 — Compliance heartbeat (scheduled checks)

**Priority:** post-beta, but see the beta caveat.
**Depends on:** S27 (register, retention, legal hold), S21 (audit trail).
**Related:** S40 (retention sweep — different job, same schedule), S55 (training
expiry), S60 (RoPA consistency checks), the task register (unnumbered).

---

#### Why

Everything RECOSA checks today is checked when a client happens to open a page.
Nothing looks at a client's compliance while they are not looking at it.

That is the wrong model for most of what compliance actually requires. Records
go stale, retention dates pass, training expires, a legal hold set during a
complaint outlives the complaint by two years because nobody revisited it.
None of those are events a client triggers; they are things that become true
through time passing, and a product that only reports on demand reports them
late or never.

Regulatory monitoring already runs on a schedule. This is the same idea pointed
at the client's own data rather than at the law.

---

#### First check: stale legal holds

The case that prompted this sprint.

A hold suspends deletion for a version relevant to a live complaint,
investigation, audit or proceeding (S27). Proceedings end. Holds do not — they
are set in a moment of urgency and released, if ever, by someone remembering.

A hold that outlives its reason is not harmless: it retains personal data past
the retention period the client set, which is a storage-limitation problem
under Art. 5(1)(e) rather than a tidiness one. The client is over-retaining
because a flag was never cleared.

**Rule:** hold set more than 30 days ago and still on →
- warning on the dashboard,
- email asking whether it is still needed.

Wording is a question, not an instruction: RECOSA does not know whether the
proceeding is over, and telling a client to release a hold on evidence in a
live matter would be worse than saying nothing. "Is this still necessary?" is
the whole message.

`legal_hold` needs a `hold_set_on` timestamp — S27 stores the flag and the
reason but not when it was set, so the 30-day clock has nothing to run from.
**Small migration, and it should land before any hold is set in anger.**

---

#### Other checks to fold in

Not exhaustive; the point of the sprint is the mechanism, and each rule is
cheap once it exists.

- **Published policy has drifted from the in-force version.** Crawl the
  client's site and compare what is live against the register. "Your website is
  showing v2; you adopted v3 in September" is a real finding — an unpublished
  policy discharges nothing under Art. 12. Uses S27's `published_at`.
  *(Added 8 Sept from the S28 scope lock.)*
- **Retention dates approaching.** A superseded version reaching `retain_until`
  within 30 days, so the client can archive a copy before it goes. Pairs with
  the S40 sweep — this warns, that deletes.
- **Documents not reviewed in a year.** In force, never superseded, never
  looked at. Not a breach, but a register nobody has revisited is usually a
  register that has drifted from the business.
- **Drafts never adopted.** Generated months ago and never put in force. Either
  the client meant to and forgot, or they abandoned it and it should be
  discarded. Both are worth a nudge.
- **Training expiring** (S55) — AI Act Art. 4 literacy, NIS2 Art. 20(2)
  management training.
- **Consistency findings** (S60) that have sat unresolved.
- **Unreviewed machine translations** (S26C `machine_unreviewed`) still
  rendering into documents.
- **Inventory not touched since a system was added.** A new vendor with no
  processing activity attached is a gap that only shows up when someone looks.

---

#### Design constraints

**Brevo content-free rule applies.** Notification emails must name no
regulation, no document name, no ticket subject — all client-authored content
may be sensitive, and Brevo click-tracking rewrites links through
`sendibt3.com` regardless. A heartbeat email says something has come up and
carries a link. Nothing more.

**One digest, not one email per finding.** A client with six stale items should
receive one message. Per-finding emails are how a product teaches people to
filter it out, and then the one that mattered is filtered too.

**Findings go to the task register**, not only to an email. An email is a
prompt; the register is the record. Without it there is no way to show an
auditor that a gap was found on one date and closed on another — and no way for
a client who deleted the email to find out what it was about.

**Nothing acts automatically.** The heartbeat warns; it never releases a hold,
never deletes, never adopts. S40's retention sweep is the only scheduled job
that removes anything, and it is deliberately a separate one.

**Idempotent and quiet.** A rule that fires every night on the same unchanged
finding is a rule the client mutes. Findings persist in the task register and
re-notify on a schedule, not on every run.

---

#### Beta caveat

The mechanism is post-beta, but **`hold_set_on` is not**. A hold set during
beta with no timestamp cannot be aged later — the information is simply not
there. Add the column with S27 or immediately after, even though nothing reads
it yet.

Same reasoning as metering the analysis feature in S27 before S46 prices it:
the data has to start accumulating before the feature that consumes it exists,
because it cannot be reconstructed afterwards.

---

### Open checks

**Is AI Act Art. 4 (AI literacy) in the obligations catalogue as in-force?**
Applies since 2 February 2025 to Providers and Deployers alike and requires
evidence of completion. The most universally applicable AI Act duty in the
target market and among the cheapest to satisfy. If absent, add with
`applies_from = 2025-02-02` and link the evidence artifact to S55.

**Resolved 18 Sept 2026.** Yes — `ai_01`, `applies_from: "2025-02-02"`,
exactly as hoped. Confirmed by reading `obligations.py` directly.

**Is there an `applies_from` row for 2 December 2026?** DPO Europe's timeline
states additional prohibited AI practices introduced by the AI Omnibus begin to
apply then, with transitional requirements. The Omnibus deferral of standalone
Annex III to 2 December 2027 is recorded; this is not. **Verify against the OJ
text of Regulation (EU) 2026/1744 — a competitor marketing page is not a
source.**

**Resolved 18 Sept 2026, while fixing the chat.py contradiction below:**
yes — `ai_10` ("No AI capability for non-consensual intimate imagery or
CSAM", Art. 5 as amended) carries `applies_from: "2026-12-02"`. The OJ-text
verification above is still outstanding; this only confirms the row exists
in the catalogue, not that the date has been checked against the primary
source.

**Is AI Act role resolved per client or per system?** Both competitors resolve
Provider/Deployer/Importer/Distributor per system and per legal entity. If the
current applicability logic holds a single role on the client record,
obligations are wrong for any client that both builds and uses AI — which is
most of them. Possible live modelling bug, not merely an S56 dependency.

**Resolved 18 Sept 2026.** Queried `information_schema.columns` directly:
`ai_role` lives on `systems`, not on `clients` — already per-system, matching
both competitors and matching `ai_03`'s own requirement ("the role must be
established per system and recorded"). The per-*legal-entity* half of the
question doesn't apply yet — RECOSA has no multi-entity data model until S48
— but that's a scope gap already tracked there, not a live bug here.

**`chat.py`'s system prompt contradicts the obligations catalogue.** It tells
clients Annex III high-risk applies from 2 August 2026. The Digital Omnibus
deferred the standalone Annex III deadline to 2 December 2027, and
`applies_from` already reflects it. A client asking the chat gets a date their
dashboard contradicts, and the date has now passed. **Client-visible wrong
answer about a legal deadline.** Not S26C; fix separately.

**Resolved 18 Sept 2026.** Fixed in `pages/chat.py`'s `answer_question()`
system prompt, alongside the S34 Part 1/2 work in the same file. The
original framing above was itself slightly imprecise: `applies_from`
doesn't move uniformly to 2 December 2027. `ai_11` (Annex III
classification/assessment) deliberately stays at 2 August 2026 — its own
description explains the substantive duties bind later but the assessment
lead time is substantial, so the prep work belongs now. Only `ai_12`,
`ai_13` and `ai_14` (the actual Art. 26 deployer duties — human oversight,
logging, informing workers) carry `applies_from: "2027-12-02"`. The
corrected prompt states both halves rather than collapsing them into one
date. Verified live: a client asking "when do the Annex III obligations
apply" now gets "substantive duties... apply from December 2, 2027, but you
must assess now whether your AI systems are in scope" — matching the
catalogue's own nuance instead of contradicting it.

**Art. 9(2) conditions beyond `employment_social_security`** *(carried from
S24)*. Both seeded paths use the same condition; the other nine are untested.
The S26B rule "special-category flag with no Art. 9(2) condition" exercises
them.

*(The S24 `selected_client["language"]` check is resolved: `pages/inventory.py`
reads `document_languages`, and S26C now derives `doc_langs` from it.)*

---

### Deferred

**Rolling retention start dates.** Some periods run from a resetting event:
prospect data three years from last contact, candidate CVs two years, each new
contact restarting the clock. A register stating "3 years" without "from last
contact" is incomplete under Art. 30(1)(f). The honest fix is a
`retention_starts_from` field, not a basis code — the code answers *why*, this
answers *when the clock starts*. An `until_last_contact` code was proposed and
dropped for conflating the two.

**Citations in reference notes.** D-51. Needs counsel review.

**Generate `reference_values_type_valid` from `VOCABULARIES.keys()`.** The
constraint is a hardcoded list of 17 value_types, edited by hand — a second
place the vocabulary list lives. It failed loudly when `retention_basis` was
seeded, which is the right direction to fail in, but it is the
derived-list-maintained-by-hand shape the single-source-of-truth principle
warns about. `inventory_seed.py` already emits the vocabularies; emitting the
`ALTER` alongside them closes it.

**Reference membership triggers.** `retention_unit`, `retention_archive_unit`,
`retention_basis_code` and `retention_archive_basis_code` are guarded only by
`validate_activity()`, which is UX rather than safety. The CHECK constraint on
`reference_values.value_type` is a different mechanism and does not cover these.

**`inventory_seed.py` writes only EN and FR.** `reference_values` has
`label_nl`, `label_de`, `note_nl`, `note_de`. The `note_fr` gap was closed this
session — every note in the table had been NULL since creation, so
`note_for(..., lang="fr")` silently returned English for every code. NL and DE
remain unwritten. S59.

**Systems grid purpose.** Resolved: absorbed into S61, which addresses the
underlying modelling problem rather than only the language one. See S26C "Not
shipped" for why translation alone would not have fixed it.

---

### External findings

**CNIL published a new RH retention référentiel on 2 April 2026** —
délibération n° 2026-031 of 29 January 2026, JO 3 April 2026, complementing the
2019 référentiel. Post-cutoff; not in scope when S26C was planned. It separates
durations imposed by legislation from recommended durations serving as
reference points — the same `statutory_*` / `regulatory_guidance` split arrived
at independently. It covers whistleblowing under the law of 21 March 2022,
where report data is kept until the final decision, which is why
`until_procedure_concluded` exists.

**CNIL named recruitment a 2026 enforcement priority** the day after
publishing, with checks on automated decision-making, candidate information and
retention periods. Direct hit on the target market; an argument for S54 to
track CNIL référentiels specifically.

**Belgian retention periods genuinely diverge.** CDE art. III.86: accounting
books seven years. Law of 20 November 2022: tax and VAT ten years from
1 January 2023. VAT revision on immovable property longer again. Social
documents — personnel register, special register, individual account and
annexes — five years. See D-50.

---

### Competitor reference data

Captured 2 September 2026. Verify before reuse.

#### DPO Europe GmbH — consultancy (Berlin, DP Group)

Fixed-price AI Act engagements: Startup Fast-Track €9,900 (4–6 wks, up to 5 AI
systems, 1 jurisdiction); Startup Premium €14,900 (+ investor DD pack);
Enterprise Standard €24,900 (8–10 wks, 5–10 systems, 2 jurisdictions);
Enterprise Premium €39,900 (12–16 wks, 11–20 systems, 3+ jurisdictions, GPAI).
Additional system €1,200; multi-jurisdiction +€2,500. Training separate
(AICP-E €1,050 + VAT; AI4DPO from €590).

Method: three phases — applicability/role/risk with separate Provider and
Deployer inventory tracks; obligations per track; governance, entity-level
obligation distribution, bias framework, vendor AI checklist.

Guarantees: evidence pack by week 4 or free extension; free documentation if a
regulator asks within 90 days; money-back if a corporate deal is lost on their
materials. Markers: €2m Hiscox indemnity, 250 projects, 50 jurisdictions.

Products: Applicability App (live — AI-assisted pre-fill from public company
information, question-tree personalisation, report plus routing to local
consultants), GDPR-Text (live), OS4DPO and **Agentic DPO** coming soon.

*Read: the apps are lead generation into billable hours. Structurally unlikely
to build depth that cannibalises consulting. Agentic DPO is the one to watch.*

#### Adequacy — SaaS (France, hosted OVHcloud)

Tiers, cumulative, **no published prices, every CTA is demo or quote**:
Start (registre, PIA, contrôle de cohérence, cartographie des transferts, plan
d'action, tiers); Essentiel (+ sollicitation, droits, contrats, mentions,
incident/violation, plan de formation); Expert (+ évaluation, bilan du DPO,
gouvernance, audit, management du risque, privacy by design). Add-ons: Form,
Legacy, Administration locale, **NIS 2** (standalone), Options IT. AI Act
module: cas d'usages, registre SIA, référentiel des modèles, dossiers de
conformité, gouvernance IA.

Platform: multi-user with fine-grained profiles, multi-entity, seven languages
(FR, EN, **NL**, IT, DE, PT, ES), multi-regulation "Multiverse", SSO plus
documented API, médiathèque, cartographie applicative, bulk edit.

Claimed: 10,000 legal entities, 99.8% uptime, 50% time saved on the register,
75% on impact assessments.

References: Solvay, OVHcloud, Naval Group, Dassault Aviation, Bolloré,
TotalEnergies, Valeo, Sopra Steria, Bouygues, Le Figaro, Generali France, AFP,
Europcar; public sector, départements, CHU Rouen, CHU Montpellier, a dozen
universities.

*Read: enterprise and public sector, sold through demos, with attached services
and AFNOR DPO training. PME is listed but nothing suggests they win there. The
risk is downmarket movement, which S54 should catch.*

#### Positioning consequences

**Adequacy manages compliance documents; RECOSA produces them.** Adequacy's
modules are registers, assessments, action plans and dashboards; its input
assistance is contextual suggestions, not generation. It has no document
library — no cookie policy, privacy policy, DPA, InfoSec policy. Its product
assumes a professional user who writes the documents. DPO Europe writes them by
hand at €9,900. The template engine is the differentiator.
*Rejected:* leading on regulation breadth — Adequacy already covers GDPR +
AI Act + NIS2 and is adding more.

**EU sovereignty demoted from headline to supporting claim in French-market
copy.** Adequacy's three headline claims are simple, secure, sovereign — hosted
at OVHcloud, 100% French, with OVHcloud itself a reference customer citing
sovereignty as the deciding factor. Sovereignty is table stakes in France, not
a wedge. Keep EU-native infrastructure and the no-CLOUD-Act statement as a
trust page and a procurement answer. In Belgium "European" reads differently
from "French" and retains some force — worth an A/B test, not an assumption.
*Rejected:* competing on sovereignty directly. Loses to an incumbent hosting at
OVHcloud.

**Published pricing retained as a deliberate differentiator.** Neither
competitor serves a founder with a credit card. Adequacy is bought by a DPO
with a budget line; RECOSA by an SME with no DPO at all.
---

### S49 — Free checks to subscription funnel — SCOPE LOCK

*22 October 2026. Decided with the user — D-115.*

**The problem.** The public quiz (S45) ends at a button that opens the
client app's *Log in* tab. The full result is already shown, so there is
nothing to sign up for; the answers are lost; email confirmation drops the
new user on a cold login page; signing up grants everything for free; and
nothing records that a signup came from the quiz.

#### The flow

1. **Quiz, ungated.** Score and band shown free. The per-area breakdown
   ("where you're weakest, what to fix first") is visible as locked.
2. **Optional email, step one.** *"Email me my full result"* — one field,
   not a wall. Submitting sends the full breakdown by email (Brevo) and
   records a lead. The visitor can skip it and go straight to signup.
   - Two checkboxes, both unticked: the result email itself needs none
     (it is what was asked for); **marketing follow-ups need explicit
     consent**, recorded with its wording and timestamp. A link to the
     privacy policy beside the field. RECOSA sells GDPR compliance; its own
     lead capture has to be the example.
3. **CTA carries the answers.** *"See your full result in RECOSA — free"*
   opens the client app on the **Sign up** tab, with the ten answers in the
   link (`?quiz=` + ten digits — answers only, never the email or anything
   personal) and `source=quiz`. The email is prefilled only if the visitor
   typed it in step 2, and then only within the same browser session, not
   through the URL.
4. **Answers survive email confirmation.** The confirmation link returns to
   the app with the quiz answers still attached (Supabase `emailRedirectTo`),
   so the first screen after confirming is the result, not a login form.
5. **Registered account = result only.** After signup the account is
   *registered*: it creates its company (the S48 form — lookup and website
   scan) and sees its full NIS2 breakdown. The quiz answers feed the
   obligation register as **declared** answers — the lowest precedence, so
   any real assessment or document overrides them.
6. **Every other page leads to the subscribe page.** Any menu click from a
   registered account opens *Subscribe*: a **14-day free trial of
   Professional, no card**, plus the plans. The S37 plan choice moves here
   from the signup form. Applies to every registered account, not only
   quiz signups.
7. **Trial end.** The account returns to the subscribe page; its data is
   kept. Until Stripe exists (S46), upgrading is *"contact us"* — an admin
   sets the plan by hand as S33 already allows.

#### The same principle for the website check

*Added 22 October, same session.* The free GDPR website check follows the
quiz's flow exactly: **free to check, the full result behind an email or
an account, everything else behind the trial.**

1. **Free check, no email.** Enter a URL, get the overall score and the
   number of issues per regulation. The findings themselves are shown as
   locked.
2. **Email for the full report.** The existing PDF report (`report.py`)
   is sent by email and the lead recorded in `quiz_leads` (a `tool`
   column: `nis2_quiz` / `website_check`). S43's rule stays: the email
   must be at the checked site's own domain — a full report about a
   company goes only to that company.
3. **Sign up to see it in the app.** Same CTA mechanism as the quiz: the
   app opens on *Sign up* with the checked site carried in the link; after
   creating the company, the audit is saved as its first audit and shown in
   full. Every other page → subscribe page with the trial.

**Where it lives.** On the public surface beside the quiz, not in
`app.py` — the same reason as D-107. This retires the anonymous branch of
`pages/audit.py`, which D-104 found unreachable behind `is_logged_in()`;
its protections move with it: S41's per-IP limit now also covers the free
check (a crawl costs real time even without an email), and S43's
domain match and per-site reuse block cover the emailed report. The
public app gains the crawler's dependencies; its `requirements.txt` stays
separate from the product's.

#### Part 2 — one step, confirmed email, own site (26 October 2026, D-119)

After using it, the user's review: two calls to action on one page (email
me the report / create an account) is one too many, and the report can be
emailed without anyone registering. Agreed with the user:

1. **One form, one promise.** *"Complete the form below and you'll get
   access to the full report, including a PDF version sent to you."* Email,
   password, marketing consent (unticked), privacy link. It creates the free
   account. The separate email-only form goes.
2. **The report follows confirmation.** The PDF (website check) or the full
   breakdown (quiz) is emailed once the address is confirmed — confirmation
   proves the address is the person's own, which the domain match alone did
   not. Also shown in full in the app on first login.
3. **Own site only, said on the page.** The free check is for your own
   website: the full report goes to an address at the site's domain. Paid
   plans check any number of sites (other brands, companies you work for) —
   the Web Audit page already has no domain rule.
4. **Brand sites on another domain** (iphone.com, email at apple.com):
   after signup, the site can be proven yours with a meta tag on its
   homepage or a DNS TXT record; the report then unlocks and is sent.
5. **Emails in the brand colours** — one layout for all of them, dark blue
   #003366 with teal #14C7D5, replacing the S6 navy/purple.

**No database change.** What the form collects rides on the new account as
Supabase user metadata (pending result, source, consent); the app copies it
to the profile on first login, and a scheduled job sends the report to
confirmed accounts that have not logged in yet.

#### Data

- `quiz_leads` — tool (`nis2_quiz` / `website_check`), email, answers or checked site, score, consent flags + wording version,
  `source`, created_at, `converted_profile_id` (set when the same email
  signs up). Retention: unconverted leads deleted after 24 months.
- `profiles` gains `subscription_status` (`registered` / `trial` /
  `active` / `expired`), `trial_ends_at`, `signup_source`.
- Measurement: quiz completions, emails given, CTA clicks, signups,
  trials started, by source. Counted, not tracked per visitor beyond the
  lead row.

#### Security — the quiz stops being write-free

D-108's quiz wrote nothing anywhere. It now writes a lead and sends an
email, so: **no service-role key in the public app.** One `SECURITY
DEFINER` function (`submit_quiz_lead`) called with the anon key, insert
only, no read-back; it rate-limits per email and refuses repeats within a
window, so the form cannot be used to mail-bomb someone else's address.
The Brevo key lives in the quiz app's secrets.

#### Before launch

- **The quiz questions and weights get a review** — they are draft
  marketing copy (header of `quiz/quiz_app.py`) and become the front door.
- Cold start on Streamlit Cloud (~10 s blank page) loses prospects; S50's
  migration is what fixes it.

#### Out of scope

- Card payment — S46. Trial-to-paid stays manual until then.
- Email nurture sequences beyond the single result email.
- Quizzes for GDPR or the AI Act — NIS2 first; same mechanism later.

---

### S53 — Breach notification workflow — SCOPE LOCK

*22 October 2026. Decided with the user — D-117. Taken ahead of S50 and the
S51 beta gate, by request.*

**The gap.** S29A wrote the procedure — first hour, is it reportable, who to
tell, deadlines. Nothing in RECOSA helps while it is happening: an incident
is never recorded, no clock starts, nothing drafts the notification.

1. **Incident register.** One row per incident, per client: what happened,
   when it was discovered (the clock), affected systems (from the S24
   inventory), personal data involved and roughly how much, status (open /
   contained / closed). GDPR Art. 33(5) requires documenting every personal
   data breach, notified or not.
2. **Guided steps.** The procedure's first hour, then the two questions —
   personal data? significant (NIS2, only if the client is in scope)? —
   and Art. 34's "high risk to people?". Every decision is recorded with its
   reason, including a decision not to notify.
3. **Clocks from discovery.** GDPR 72 h; NIS2 early warning 24 h,
   notification 72 h, final report one month **after the notification**
   (CCB's own wording — not after discovery). On the incident, the
   Dashboard and the action plan; overdue in red.
4. **Drafts, not submissions.** Pre-filled texts to paste into the
   authority's own portal, in the client's document languages: the GDPR
   notification (Art. 33(3) a–d), the three NIS2 reports (contents per CCB),
   the message to data subjects (Art. 34(2)), and — where the client is a
   processor — the notice to each affected controller (Art. 33(2)), found
   from the systems via activities and counterparties. Templates, no LLM.
5. **Recording what was sent** — when, reference number, by whom. A
   recorded notification stops its clock.
6. **Closing review** — root cause, what changed. Evidence for the annual
   report (S60).
7. **Email reminders** from the first open incident: an hourly job warns
   the account before a deadline and when one is missed, once per stage.

**Choices:** templates not LLM (a notification is a legal statement);
anyone with access to the client can log one (the procedure says report
without judging); subscribed and trial accounts only (S49's gate).

**Authority channels, checked 22 Oct on the authorities' own sites:**
- BE, GDPR: APD portal, `moncompte.autoriteprotectiondonnees.be`; email
  notifications are not processed; submission in NL, FR or DE.
- BE, NIS2: CCB — `notif.safeonweb.be`, option "NIS2 Entity"; emergency
  +32 2 501 05 60; `incident@ccb.belgium.be`; guide on
  `ccb.belgium.be/cert/report-incident/nis2-notifications-howto`.
- FR, NIS2/incident: ANSSI's "Incident" link → `club.ssi.gouv.fr/#/declarations`.
- FR, GDPR: the CNIL's online service, `notifications.cnil.fr/notifications/`
  — confirmed 26 Oct (in maintenance on 22 Oct); `migration_s53_cnil.sql`.

#### Part 2 — incident team, documented flow, legal gaps (23 October 2026, D-118)

Checked part 1 against GDPR Art. 33/34 and NIS2 Art. 23 with the user;
the gaps and the missing flow are this part's scope.

**Incident team.** Per client: name, role (incident lead, deputy, IT,
external IT provider, DPO / privacy contact, management, legal,
communications, insurer, other), email, phone, and when they are alerted
(every incident / personal data involved / significant NIS2 incident). An
optional contractual deadline in hours per contact (an insurer's 48 h)
becomes its own clock. The procedure document shows the list (template
version 2); the free-text roles insert stays as the narrative.

**The documented flow**, as the steps of each incident:
1. *Logged* — the clock starts; the team members marked "every incident"
   are emailed a short alert (content-light), recorded with recipients.
2. *First hour* — the procedure's steps; contained.
3. *Assess* — with reasons; when the answers newly make it a personal data
   breach or a significant incident, the members marked for that are
   alerted.
4. *Notify* — each recipient with who sends it, the portal, the draft;
   *the text actually sent is stored* with the reference.
5. *Follow up* — supplementary information (Art. 33(4)), the CSIRT's
   intermediate report on request, authority questions and answers as
   notes, the progress report.
6. *Close and review* — root cause, what changed.
7. *Incident file* — one document per incident: facts, decisions with
   reasons, every text sent with its reference, timeline. For an authority
   or auditor who asks; feeds S60.

**Legal gaps closed:**
- GDPR trigger is the risk test, not "personal data involved": no risk /
  risk / high risk. *No risk* → not notified, reason recorded (Art. 33(1),
  33(5)).
- Late GDPR notification carries the reasons for the delay (Art. 33(1)).
- Art. 34(3) exemptions recorded: data unintelligible (encryption),
  subsequent measures, or a public communication instead (disproportionate
  effort).
- Categories of data subjects, not only of data (Art. 33(3)(a)).
- NIS2: informing recipients of the service where they are likely to be
  affected (Art. 23(1)); the intermediate report on the CSIRT's request
  (Art. 23(4)(c)); the progress report when the incident is still being
  handled at the final report's date, the final report then due one month
  after handling ends (Art. 23(4)(e)).
- Contractual deadlines: the client's promised notice to its own clients
  (DPA clauses) in hours, replacing "without undue delay" when set.

**Still out:** submitting to authorities; sector regimes (DORA, telecom,
trust services); counsel's review, which this does not replace.

**Out of scope:** submitting to authorities, LLM drafting, incidents
across several clients at once (S54), sector-specific regimes (DORA, eIDAS
trust services' 24 h).

### S54 — Enterprise multi-seat/multi-division — SCOPE NOTE (28 Oct) — DELIVERED 28 OCT (D-128)

Not a scope lock yet: what it adds, agreed with the user 28 Oct. Kept
simple on purpose.

**What exists today.** One company with a team (S38: the owner invites by
email, every member has full access, only the owner invites or removes).
One consultant with unrelated clients (S47, Advisory). The `enterprise`
tier exists since 27 Oct but changes nothing.

**What S54 adds.**

1. **A group** — several companies or divisions under one Enterprise
   account, each with its own compliance status, documents and tasks.
2. **People per company or division** — a user sees the entities they are
   assigned to; a group-level user sees all of them.
3. **Roles** (added by the user; three, decided 28 Oct) — today every
   member can do everything. S54 gives each person one role per entity:
   - *admin* — manages people, roles and settings, and everything a
     contributor does;
   - *contributor* — the compliance work: edits data, generates and adopts
     documents, handles tasks and incidents;
   - *read-only* — sees everything, changes nothing (an external auditor,
     the DPO, a manager, the board).
   Enforced in RLS, as D-06 and D-62 require, not only by hiding buttons.
4. **A group overview** — the entities side by side.
5. **Audit of everything** (by the user: "they all need to be tracked").
   Every change, by whom, on which entity, when. Today `audit_log` (S21)
   has 15 write calls covering documents, assessments, gap runs, website
   audits, obligations, incidents and support tickets. Not tracked today,
   and needed once several people share an account:
   - team changes: invite, remove, role change;
   - inventory edits (systems, activities, vendors);
   - company profile edits;
   - task register changes;
   - plan and settings changes;
   - sign-ins.
   Each row records the acting user and the entity. Group admins read the
   trail across all their entities; an entity's users read their own (the
   client-side Activity page, `app_pages/activity.py`, already reads
   `audit_log`). The trail must be append-only for every user: check its
policies at scope lock.

**Data model (decided 28 Oct):** a division or subsidiary is a `clients`
row, as today, grouped under a new parent group. Documents, tasks,
inventory and the audit trail are already per client, so they are reused,
not rebuilt. Not a new kind of workspace.

**Open at scope lock:** whether the group overview rolls up scores;
billing per seat or per entity (S46).

---

## 4. Decision register

The load-bearing decisions. Each records what was chosen, what was rejected,
and why — the last being the part that matters.

### D-01 — Template-first document generation
*Aug 2026. Supersedes per-client LLM generation.*

The LLM builds and maintains **versioned templates offline** under review;
runtime does merge-field rendering, with the LLM reserved for genuinely
client-specific inserts.

Reasons, in priority order:

1. **Legal reviewability.** A lawyer can review a template once. A lawyer
   cannot review every document the platform emits. For a product whose value
   proposition is "this makes you compliant," this is close to decisive.
2. **Determinism.** Generation ran at temperature 0.3, so identical inputs
   produced different documents.
3. **Regulatory-update propagation.** You can only tell a client what changed
   if you know what is in their document.
4. **Omission risk.** An LLM can silently drop a required element; a template
   with fixed required sections cannot.

*Supporting evidence:* privacy policy review scores went from 30–40% to ~80%
precisely by constraining the prompt toward a fixed structure. The logical
endpoint of that trajectory is to stop paying a model to rediscover the
structure each time.

**Tiers:** Tier 1 pure template, no runtime LLM (RoPA — inventing processing
activities is actively wrong; DPA — Art. 28(3) clauses are prescribed; Cookie
Policy). Tier 2 template with ~10–20% LLM inserts (Privacy Policy, InfoSec,
BCP, Data Breach). Tier 3 genuine per-client assessment (DPIA — closer to the
gap engine than to docgen).

**Design rules:** block on missing required fields, visible placeholders for
optional ones; boolean conditionals only, no loops or nesting; materiality per
version (`minor` = silent, `recommended` = in-app flag, `required` = flag +
email); every generated document stamps `template_version_id` (cheap now,
impossible to retrofit); staleness nudges are content-free and escalate at day
7 and day 30 then stop, with every flag written to the audit trail.

**Open:** language scope. Templates are maintained per language, so four
languages is 4× maintenance forever. Decide FR/EN first vs all four rather than
drifting into it.

### D-02 — Single source of truth for obligations
*S23.*

Everything derives from `obligations.py`. Never maintain a parallel mapping in
another file — three of them existed and all three disagreed.

The distinction that fixed the scoring bug: **"which obligations should I check
when reviewing this document" and "which obligations does this document
actually satisfy" are different questions.** Hence `DOC_OBLIGATIONS` (wider
review set, reported) vs `DOC_SCORING_OBLIGATIONS` (primary `doc_type` only,
scored). The old code conflated them, so a complete privacy policy scored as
partial.

### D-03 — Reference data in Postgres, authored in Python
*S24. Deliberately reverses D-02's precedent for this data only.*

Vocabularies and the vendor catalogue live in Postgres tables, not Python
constants. Three roadmap items force it:

- The S43 scanner resolves domains to vendors **by query**, against a table
  growing to hundreds of rows.
- Labels need per-language translation; codes do not.
- S47 Enterprise taxonomies are per-workspace **by definition**, which a module
  constant cannot express.

Authoring still happens in Python: `inventory_seed.py` holds the content, emits
idempotent seed SQL, and is **never read at runtime**. `inventory.py` reads the
tables. Authoring wants a reviewable diff; serving wants a queryable table.

**Consequence:** vocabulary codes are **append-only**. Never rename or delete —
client rows hold them as plain text in `TEXT[]` columns, so a rename orphans
live compliance data and only the orphan check would notice. Retire via
`active = FALSE`.

### D-04 — Business rules as data, not comments
*S24.*

`catalogue_principles` stores the rules behind the catalogue defaults, with an
`audience` column separating client-facing statements from internal reasoning.
RLS filters on audience, so internal notes are unreadable from the client app
rather than merely unrendered.

**The stronger form of this rule: write principles as executable checks, not
prose.** The retention principle was encoded as a `self_check` rule — an
activity cannot both mark its retention statutory and carry a default — and it
immediately caught three Microsoft 365 activities written minutes earlier that
violated it. The prose version had been stated and violated in the same file.

Client-facing principles as of S24:

1. Catalogue values are **starting points, not findings**.
2. **Retention comes from the law, not the vendor.** Pre-fill only where the
   vendor genuinely determines the period (Google Analytics' 14 months is a GA
   setting). "5 years after end of employment" is Belgian social-document law
   and wrong for a French client.
3. **Processor by default, joint controller where arguable.** Meta Pixel and
   LinkedIn Insight Tag ship as joint controllers per *Fashion ID* (C-40/17);
   Google Analytics ships as processor with the counter-argument surfaced.
4. **AI features assumed off.** Copilot, Gemini and Slack AI seed as `none` and
   ask — assuming Copilot is on attaches AI Act deployer duties to a tenant
   that never touched it.
5. **An unanswered question is a gap, not an error.** Block only on
   contradiction.
6. **Deleting a system keeps its activities.** Swapping payroll providers must
   not erase the payroll RoPA row.
7. **Cookies recorded at vendor level** until the S43 scanner supplies names
   and durations.

### D-05 — EU sovereignty and the Brevo boundary

No CLOUD Act exposure anywhere. Brevo is limited to **content-free** nudge
notifications: compliance content — document bodies, ticket subjects,
categories, severities, regulation names — must never leave RECOSA by email.
Internal workflow messaging stays in-app (see S51).

### D-06 — RLS covers every operation, always
*Learned from three S21 incidents.*

Write all policies for a table together. A table with RLS enabled and no
policies denies everything silently; partial coverage fails in ways that take
days to find.

**The one intentional exception**, documented so a later audit does not "fix"
it: the S24 reference tables have SELECT-only policies. The **absence** of
INSERT/UPDATE/DELETE is the access control, and the service-role seed bypasses
RLS.

### D-07 — Sequencing by GTM priority

Commercial-launch essentials (deletion, billing, onboarding, audit) before
Advisory and Enterprise segment features. Multi-user for Professional before
billing. Advisory and Enterprise only after the commercial cluster is stable.

### D-08 — Sprint methodology

Small, single-purpose, coherent sprints with explicit scope-lock before
building. Honest scope assessment over optimistic commitment. Features deferred
cleanly rather than patched in. Full file replacements over diffs.

---

### D-09 — RECOSA is a compliance command centre, not a document generator
*Aug 2026. Reconstructed 4 Sept from session notes — original text lost.*

Generating a document is the start of an obligation, not the end of one. A
client needs to know what they adopted, when it took effect, what replaced it,
and which versions are now out of date because the law moved. None of that is
answerable from a folder of files.

This inserted the document register as **S27** and moved every sprint below it
by one, putting the beta gate at S34.

It also accepts a premise: **generated documents will never fully match a
client's design wishes.** That is what makes S49 theme-only — logo, primary
colour, footer, font — rather than an attempt at full layout control.

### D-10 — Templates carry semantics, not presentation
*Aug 2026. Reconstructed 4 Sept — original text lost.*

A template says "this is a level 2 heading", never "this is 14pt bold navy".
One template then serves every client theme, which is what keeps template-first
intact: a lawyer reviews one template, not one per client.

Two consequences acted on in S25 at no cost: a `theme` parameter threaded
through the renderer and every block renderer from the first line, unused until
S49; and a nullable `brand_profile_version` alongside `template_version_id`,
because a regenerated document differs on two independent axes and without both
"why does this look different from what we filed?" has no answer in the data.

### D-11 — Template bodies are markdown
*Aug 2026. Recovered 4 Sept — largely intact.*

Bodies are stored as **markdown text**, with all tabular content handled by
block renderers so markdown never has to express a table.

*Rejected — DOCX as the template.* Tempting: authoring in Word, native styling,
`docxtpl` exists for exactly this. Ruled out by D-10, because styling baked
into the file means either one template per client per document type — which
destroys template-first — or rewriting styles inside a `.docx` at render time.
It also makes version history a series of opaque zip archives, removing the
readable diff D-01's reviewability argument depends on, and forecloses HTML
output for clients who want to publish a policy on their own site.

*Rejected — structured JSON section list.* Maps one-to-one onto `python-docx`
calls, so styling is explicit and there is no conversion layer to debug. Lost
on two counts: authoring and reviewing a legal document as a JSON array is
unpleasant and the diffs are noisy, which cuts against the property D-01 needs
most; and it is the format most at risk under D-10, since nothing stops a
`color` key being added when one document needs a tweak, and once one has, all
subsequent ones will.

*Why markdown wins.* `##` is semantic and markdown can barely express anything
else, so D-10 is enforced by the format rather than by discipline. Diffs are
readable by a non-technical reviewer. In-app preview is cheap. HTML output
comes nearly free.

*The cost, accepted.* A markdown→`python-docx` converter plus a style map, and
markdown carries no information about *which* Heading 2 style. That style map
is where D-10's branding lives, so the work is not wasted — it is the same work
arriving earlier. Because tables are block renderers, the converter handles
only headings, paragraphs, lists and inline emphasis: a small closed set
written once, not an open-ended markdown implementation.

---

### D-12 to D-42 — LOST

**These numbers were used. Their text did not survive.**

`docs/SPRINT_LOG.md` was never committed to git. D-12 through D-42 were added
to a local copy across the S25, S26 and S26A sessions and are gone, except
where a working document happened to record them — D-42 and D-43 below were
recovered that way.

**Do not reuse these numbers**, and do not reconstruct them from chat
summaries. A summary records what was decided, not the rejected alternative,
and the rejected alternative is the load-bearing part. On 3 Sept 2026 a
correct decision (D-40) was nearly reversed by accident; what caught it was its
recorded *rejected alternative*, not its conclusion. A summary saying "decided
X" would not have.

Known from use, without their reasoning:
- **D-40** — `doc_type = "dpa"` unambiguously means the processor-side
  agreement. *Rejected: a second doc_type for the vendor side — two codes
  differing only in direction is the `"rop"`/`"ropa"` shape, and the vendor
  side is not a document at all.* (Reasoning survives because it was quoted in
  the 3 Sept session.)
- **D-41** — Annex I is left blank for the controller to complete on signature.
- **D-42** — clause text must be *verified* rather than trusted: counsel
  reviews a diff against the Official Journal.

---

### D-43 — commercial terms on the client's own contract are not scored

*Referenced by D-44 as its basis; the original entry did not survive.*

Where a DPA clause calls for a term between the client and THEIR customer —
a notice period, an assistance commitment — RECOSA supplies a defensible
default the client can edit, and does not score the answer.

It is their contract. A period they negotiate is a commercial choice, not a
compliance failure, and scoring it would tell a client they are non-compliant
for agreeing something lawful.

### D-44 — Annex III parts 2 and 3 get RECOSA defaults, editable, not scored

Clause 8(d) requires Annex III to set out the measures by which the processor
assists the controller, and the scope and extent of that assistance. The
closing paragraph of Clause 9.2 requires the further elements provided when
assisting with breach notification.

Neither has an S24 source: `security_measures` are controls, assistance is a
service commitment. They answer different questions.

*Rejected:* leaving them blank — emits a DPA that fails its own clauses.
*Rejected:* deriving them from `security_measures` — answers a different
question and would read as an assertion the client never made.

**Adopted:** a RECOSA-authored default the client edits, on the D-43 reasoning.
Part 3 is the more determinate of the two, since Clause 9.2(a)–(c) already
fixes the minimum content and the default adds only the routing.

**Not a `readiness()` check.** Columns landed in `migration_s26a.sql`:
`sub_processor_notice_days`, `dpa_assistance_text`, `dpa_breach_elements_text`.

### Correction 5 — Section I as first committed modified clause text

Clauses 1(b), 1(e), 1(f), 3(a), 3(b) and 3(c) carry "and/or Regulation (EU)
2018/1725" in the Official Journal with **no** `[OPTION]` markers. Only five
places in the whole instrument are marked choices: Clause 1(a), 8(c)(4),
9.1(b), 9.1(c), and the closing paragraph of 9.2.

Stripping the unmarked EUDPR references is a Clause 2(a) modification. It is
also self-defeating: the verification method is a diff against the OJ, so a
body containing authorised deviations can never diff clean and the reviewer has
to hold a mental list of which differences are acceptable.

Resolved by construction — the body is no longer transcribed at all.

### Correction 6 — Annex IV is emitted, not omitted

Annex IV is not used (Option 2 is taken), but Clause 1(d) makes Annexes I to IV
integral to the Clauses. An annex stating why it is empty reads better than a
dangling reference to one that is missing.

### Correction 7 — the sub-processor scoping was wrong twice over

First: `role` is not on `systems`. It is on `activity_systems`, because a
vendor can be processor for one activity and joint controller for another.

Second, and worse: filtering the whole inventory lists every vendor the client
uses, including those touching only their own controller-side data. That names,
in a signed contract, vendors which never see the customer's data — and each
name is one the controller may object to under Clause 7.7(a). **Over-naming is
not the safe direction.**

Correct predicate: systems joined to activities with
`controller_role = 'processor'`, excluding `_NON_RECIPIENT_ROLES`.

### File layout — the clause text is downloaded, not authored

- `templates/raw/dpa_scc_{en,fr}.oj.md` — the Annex of CELEX:32021D0915,
  committed unedited. Never hand-edited.
- `template_seed_dpa_patch.py` — applies six documented edits and asserts each
  anchor. Contains no clause wording: every resolved option is regex-captured
  out of the raw text and re-emitted.
- `templates/dpa_scc_{en,fr}.md` — generated. Regenerating reverts any hand
  edit silently, so the header says so.

**Why this beats a transcription (D-42).** A hand-typed transcription needs
100% verification. A downloaded file needs only the patch reviewed — six edits,
each asserted, none rewriting Commission wording. **Counsel reviews a diff, not
a contract.**

### Constraint — `.gitattributes` line endings

`templates/*.md text eol=lf`, and the same for `templates/raw/*.md`.

`body_from_file()` normalises defensively, but the attribute is the real fix:
with `core.autocrlf=true`, an LF-committed file arrives as CRLF on a Windows
checkout through nobody's fault, and the seed's line-ending check would make it
unrunnable there.

### Learning — a ✅ in a handover is a claim about belief, not about disk

`body_from_file()` was marked *written, parses* in the S26A handover. It was
not in `template_seed_lib.py`, and that file did not import `Path`. Two of the
four ✅ items in that handover were carried forward from intent rather than
from the file, and the third contained correction 5.

**Verify against the file, not against the handover** — including handovers
written by Claude at the end of a session.

### Carried forward from S26A

- ~~**`activity_systems.role` vs `system_role` is unverified.**~~ **Resolved
  18 Sept 2026.** Queried `information_schema.columns` directly: the column
  is genuinely `role`. `_load_vendor_rows`'s `.select("system_id, role")` was
  correct the whole time — this was never a live bug, just an unconfirmed
  worry that turned out fine. Found while auditing the sprint log's open
  items against live code rather than trusting either the comment or the
  code's own assumption.
- **`registered_address` gets `"  \\n"` hard breaks in `build_values`.** In
  Annex I it sits indented under a numbered list item — eyeball the first
  render. *(Not observed as a problem in the 3 Sept generated DPA, but not
  specifically checked either. Still not checked as of 18 Sept — needs an
  actual generated DPA opened and read, not a code check.)*

---

### D-54 — `dpa_governing_law` does not exist and never did

Memory carried a fourth D-44 field. `DPA_FIELDS` deliberately shares no
jurisdiction fields: these Clauses are a Union instrument applying identically
in every Member State, and Clause 2(a) forbids varying them. Three columns, not
four.

### D-55 — `doc_type` stays `"dpa"`; the legacy intake is guarded, not renamed

An apparent collision was found between the templated DPA (client as processor)
and the LLM intake in `pages/documents.py` asking for "the company processing
data on your behalf" (client as controller). A rename to `dpa_processor` was
written and then reverted.

**D-40 had already decided this**, and its recorded *rejected alternative* is
what caught the error: a second doc_type differing only in direction is the
`"rop"`/`"ropa"` shape, and the vendor side is not a document at all — it is
discharged by holding the vendor's DPA and recording it against the system.
`"dpa"` is therefore unambiguous.

What looked like a collision was stale code. The intake is now guarded with
`and not use_template`, keeping it for the Advisory path, which has no
`client_id` and so no inventory to build Annex II from. Retirement is an S28
decision.

*The decision register earned its keep here. Without D-40's rejected-alternative
note, a correct decision would have been silently reversed.*

### D-46 — S26C lands before S27

S27 stamps and registers documents; one
stamped into a supersession chain with half-English annexes is harder to
unwind than one not yet generated. The problem also degrades with use.
*Rejected:* post-beta — the cost scales with the number of activities already
in the database.

### D-47 — client text is JSONB; catalogue text stays suffix columns

The
catalogue is RECOSA-authored with a fixed language set, so `name_en`/`name_fr`
is right there. Client data is per-client with a growing set, and suffix
columns would mean `ALTER TABLE` per language forever — the trap flagged for
S59. *Rejected:* suffix columns for consistency. Consistency of mechanism is
worth less than not migrating the table every time a language is added.

### D-48 — retention is not backfilled

Parsing "5 years (social documents,
Belgian law)" back into a number, a unit and a basis is the guesswork this
sprint removes, and a wrong retention period in a filed register is worse than
a blank one. Rows keep legacy text until a human confirms the structure.
*Accepted cost:* mixed structured and unstructured rows for as long as it takes
clients to revisit them, and `build_retention_cells()` must fall back whole.

### D-49 — retention has two phases, not one period

CNIL separates *base
active* from *archivage intermédiaire*; the two have different durations and
different bases. Payroll is active for the employment, then five years as a
social document. Collapsing them either overstates how long data is in use or
understates how long it is held, and Art. 30(1)(f) asks for envisaged erasure
limits — both errors are wrong answers. In a DPA it is worse than imprecise:
Clause 7.3 confines processing to the duration Annex II states, so the
understatement is a breach of the clause. *Rejected:* one period plus a
free-text qualifier — reintroduces the untranslatable prose.

### D-50 — retention basis codes name the KIND of reason, never the period.
Belgium is why: CDE art. III.86 requires accounting books kept seven years; the
law of 20 November 2022 extended tax and VAT retention to ten years from
1 January 2023, aligned with the fraud limitation period; VAT revision on
immovable property runs longer again. Published sources disagree because they
describe different obligations. A code reading "accounting — 7 years" would be
right under the CDE and wrong under the CIR. Hence `statutory_accounting` and
`statutory_tax_vat` are separate codes.

### D-51 — reference notes stay generic; citations deferred

A cited note is
RECOSA asserting what national law requires, inside a filed register, in a
product sold as a compliance tool — the same risk class as D-42, and it needs
counsel review before it ships.

### D-52 — `vendor_determined` is not a retention basis

Who set a period is
not why it is defensible. The catalogue already carries `retention_is_statutory`,
and the S24 catalogue principle — which caught three Microsoft 365 activities
minutes after being written — exists to stop vendor-set periods being filed as
the client's own basis.

### D-53 — translation is generated on save, and failure is not an error

A
widget inside `st.form` does not trigger a rerun (the S26 comment in
`pages/inventory.py` says so, which is why the system multiselect sits outside
it), so an on-demand button is impossible. The save therefore goes through with
the translation outstanding: the client's own text is what matters, and
blocking a save on an LLM call means the inventory form stops working whenever
Mistral is slow. *Accepted cost:* saves can quietly produce untranslated rows,
so the gap must be visible — currently the summary table, properly the task
register.

### D-56 — no privileged source language in the activity form

One column per
document language, side by side, and **no box is ever pre-filled from another
language**.

The first version made the client's UI language the primary input with the
others in an expander. It read as a master language, and worse: the primary box
fell back to the legacy column, so backfilled English appeared under a box
labelled NL. Saving would have written `{"name": {"nl": "human"}}` — the
database asserting a human confirmed an English sentence as Dutch, with the
Dutch register then rendering it. Found in testing, before any data was
written.

Consequences: legacy text whose language is unknown is surfaced as a warning
for the client to place, never guessed into a column; the translation source is
whichever column the client actually filled, so it varies per save; and editing
a draft *is* the confirmation, with no separate approve control to forget.

### D-57 — version numbers are assigned at ADOPTION, not generation.
Drafts carry `version = NULL`.

A version number is a public fact: it appears on the document, a data subject
may cite it, and the Belgian DPA guidance asks for policies to be dated and
version-numbered so a client can say which one applied when. If three drafts
consume v4, v5 and v6 and only the last is adopted, the published sequence
reads v3 → v6 and the gap is unexplainable. "We generated them and threw them
away" invites a question better not asked.

Consequence, and the reason this is not merely cosmetic: **discarding a draft
is now safe**. Nothing points at it and no number was spent, so
`delete_draft_document` can remove it and its storage object without leaving a
hole in the record.

Second consequence: it narrows the race in the old `register_client_document`,
which read the current version and inserted version + 1 with no atomicity. Two
concurrent generations computed the same number and both succeeded. Numbering
now happens rarely and deliberately, and a unique index closes what remains.

### D-58 — generation is not adoption, and the client supplies the date.
Generating wrote `is_current = TRUE`, so the register asserted a DPA was in
force from the moment it was produced, with an effective date RECOSA had
invented. For an unsigned contract that is simply false.

`adopted_at` (system, immutable, audit evidence) and `effective_from` (client
fact, editable) are separate columns. A policy approved on the 3rd and
published on the 15th applies from the 15th; a DPA countersigned last week
applies from last week, before it existed in RECOSA. Collapsing them makes
"what were we operating under in March" unanswerable, which is the whole reason
superseded versions are retained.

*Migration decision:* existing rows backfilled as `in_force`, not `draft`, so
no current client's gap score regressed. Only new documents acquire the step.

### D-59 — six register states, and NOT_GENERATED is not NOT_AVAILABLE.

| state | meaning | whose |
|---|---|---|
| `in_force` | adopted in every required language | — |
| `partial` | adopted in some | client |
| `draft` | produced, never adopted | client |
| `not_generated` | template exists, client has not produced it | client |
| `not_available` | **no RECOSA template in that language** | **ours** |
| `archived` | retired, nothing replaced it | client |

The two middle-red states look identical on a dashboard and are opposite
findings. Showing "not available in NL" as the client's failure blames them for
a template nobody has written.

Consequences: `not_available` renders blue, not red — red on a row the client
cannot act on reads as an accusation. `CLIENT_ACTIONABLE` is a table, not a
judgement each caller re-makes, because it is easy to get backwards and
expensive when it is. And `coverage()` **excludes** `not_available` from the
denominator, reporting it separately as `blocked_on_us`: a client's compliance
percentage must not fall because RECOSA has not written a Dutch template. That
is billing them for our backlog, and it is the kind of thing a competitor
would put in a comparison table.

**Correction, same session.** The first implementation excluded whole documents
whose EVERY language was unavailable, not individual languages. A client with
NL and FR documents, a French DPA in force and no Dutch template scored
`partial`, and `coverage()` counts partial as not covered — so a client who had
done everything available to them read **0 / 7, 0%**. The principle was right
and the code inverted it.

The test is not "is every required language in force" but "is every language we
can actually serve in force". Unavailable languages stay in the breakdown and
in the note, because the gap is real and should be visible — it is just not
theirs. `coverage()` gained `partly_blocked` for documents counted as in force
but still missing a language RECOSA cannot produce, so the headline figure is
not mistaken for full coverage.

### D-60 — `template_languages=None` means "not checked", not "none exist".
An empty set asserts RECOSA has no template; `None` says the lookup failed.
`document_status()` reports `not_generated` on `None` rather than claiming its
own gap, because telling a client we cannot help them on the strength of a
failed query is worse than telling them to generate a document they could.

Related: `pages/documents.py` still infers "no in-force template in that
language yet" by subtracting generated languages from the client's list. That
is a guess and it is sometimes wrong — it says the template does not exist when
the client simply has not generated it. `get_template_languages()` is the fact;
the message should be moved onto it.

### D-61 — compliance logic goes in pure modules; pages only render.
`register.py` has no Streamlit, no Supabase, no I/O. It takes plain data and
returns plain data; the caller fetches rows and picks a colour.

Two reasons. Portability: the logic deciding whether a client is covered should
not be entangled with the framework drawing the screen, so moving off Streamlit
is a rendering job rather than a re-derivation of compliance rules.
Testability: `document_status()` was exercised against seven awkward cases in a
second; the same logic as branches inside a page can only be tested by
clicking, which means it is not tested — and it decides what a client is told
about their own compliance.

**Scope:** applied to new register logic only. Retrofitting the whole app is
its own sprint, not something to absorb here.

### D-62 — the status guard lives in the store, not the page.
`delete_draft_document` refuses anything not in `draft` status. `pages/gap.py`
already writes to `client_documents` outside the store layer, so a check living
only in a page is a check that can be walked around — and the rows it protects
are the accountability record that retention and legal hold exist to preserve.

Deleting a draft also removes its storage object. Deleting the row alone would
orphan the file: invisible in the product, still stored, still the client's
personal data. The `documents` generation-log row is deliberately KEPT — that a
generation happened is true whether or not its output was retained — and an
audit event records the discard.

### D-63 — legal hold set and release are audited

Adoption, archiving and draft deletion wrote audit events from the start.
Legal hold did not, and it is the one where the trail matters most.

A hold is a statement about live litigation or an investigation. Setting one
says the document matters to a live matter; **releasing one is what allows it
to be deleted.** If that decision is later questioned, the absence of a record
is the problem — nobody can show who decided, when, or on what basis, and
spoliation arguments turn on exactly that.

Worse, and self-inflicted: `hold_set_on` is cleared on release so the next hold
ages from its own start (S62). That meant releasing a hold erased the fact it
had ever existed — a document held for two years became indistinguishable from
one never held. `set_legal_hold` now reads the row BEFORE updating, so the
duration survives into the event.

Reasons are **optional on both sides**. This control is used during a live
matter and a required field there is friction at the worst possible moment. But
the reason is recorded whenever given, and the release event carries the reason
the hold was originally placed, so the two read as one story rather than as an
unexplained reversal.

### D-64 — timestamps are written offset-aware and displayed in Brussels time

`datetime.utcnow()` returns a NAIVE datetime that claims to be UTC without
recording it. Written to a `timestamptz` column with no offset, Postgres
interpreted it as the connection's timezone: a 17:04 UTC event was stored and
displayed as 17:04 while Brussels was on 19:04.

Fixed at **six** call sites in `database.py`, not the two that were visible.
The other four — `approved_at`, `read_at`, `detected_at`, `kb_ingested_at` —
had the identical defect and leaving them would have been the divergence
pattern.

Rows written before the fix cannot be reliably corrected: the offset they were
meant to carry was never recorded. `_local()` assumes UTC for naive values,
which is the best available answer rather than a correct one.

Display is a separate choice. Streamlit runs server-side, so there is no
browser timezone to fall back on. `DISPLAY_TZ_NAME = "Europe/Brussels"` for
everyone, **labelled in the caption** — a mislabelled timestamp in an audit log
is worse than an honest one in the wrong zone, because an auditor comparing it
against an email header needs to know which zone they are reading. Falls back
to UTC with the label changed to match if `tzdata` is absent from the image.

*Carried:* this becomes a per-client setting the first time there is a client
outside Belgium. One constant, one place.

### D-65 — `event_subtype` means two different things

| event_type | what event_subtype holds |
|---|---|
| `document` (S27) | the ACTION — `adopted`, `hold_set`, `draft_deleted` |
| `document_generated` (pre-S27) | the DOCUMENT — `dpa`, `ropa_controller` |

Reading it as one produced **"Dpa"** in the Action column of the activity log.
Neither writer is wrong on its own; they were written months apart and never
compared.

Resolved at **display time** via an `ACTION_IN_SUBTYPE` set, not in the data.
Audit rows are immutable by design, and correcting this in the table would mean
rewriting history to make a column render better.

*The general shape, and it is new:* **a column whose meaning depends on a
sibling column.** Not the same as the `if use_template:` family — nothing here
was left behind by a widening assumption. Two writers independently chose a
reasonable meaning for a shared field, and neither could see the other. Worth
watching for wherever a `*_subtype` or `*_kind` column exists.
---

### D-66 — "Zero US cloud exposure" is not true today. Fix the copy this week.

recosa.eu claims **zero US cloud exposure**. It does not hold:

| Layer | Provider | Jurisdiction |
|---|---|---|
| Application | Streamlit Community Cloud | Snowflake, US |
| Database, auth, storage | Supabase | Delaware corporation, **and Frankfurt runs on AWS** — two layers |
| Monitoring cron | GitHub Actions | Microsoft, US |
| Vector store | Qdrant Cloud `eu-central-1` | EU region, but AWS |
| LLM | Mistral | French — clean |

Supabase Frankfurt gives **data residency**, which is what most buyers mean
when they ask. It does not give **sovereignty**: the CLOUD Act reaches US
providers over data they control regardless of where it sits. Data residency
tells you where the bits are; sovereignty tells you which legal system can
compel access.

**This is the most urgent item in this log**, ahead of the outage that surfaced
it. An outage is embarrassing. A marketing claim a prospect's counsel can
disprove in one search is a different order of problem — and RECOSA's buyers
are compliance people who check exactly this. It also sits badly with what
RECOSA sells, which is helping clients avoid unsupportable compliance
statements.

**Adopted, immediately:** change the copy to a claim that is true and
verifiable — EU data residency, data in Frankfurt — and keep it until the
infrastructure supports the stronger one. An afternoon on the Framer site.

*Rejected:* leaving the claim up until the migration lands. The migration will
not complete before beta on any honest estimate, and every week the claim
stands is a week a prospect might act on it.

*Note:* this is a known pattern, not an unusual failure — a B2B SaaS picks
Supabase for the developer experience, grows to enterprise customers, and finds
that Frankfurt-on-AWS fails a Schrems II analysis.

### D-67 — Move to European infrastructure BEFORE beta, not after

Two outages in two months, neither caused by RECOSA, both taking the client app
and the admin back-office down together — the Starlette break and the
8 Sept apt failure. That alone would argue for moving. D-66 decides it.

*Rejected:* migrating after beta. Every client onboarded on the current
infrastructure is a client whose data has been processed there, and a later
migration is a migration with live clients on it — with a cutover, a support
burden, and a conversation about why their data moved.

**Consequence for the roadmap:** this precedes S40 (the beta gate). It is not
optional work that fits if there is time.

**Candidates** consistent with the positioning: Scaleway, OVHcloud, Hetzner,
Clever Cloud. `packages.txt` disappears as a failure mode — LibreOffice becomes
an image layer RECOSA controls rather than an apt call against Debian mirrors
inside someone else's container.

### D-68 — Self-host Supabase; do not replace it

Supabase is open-source and the whole stack self-hosts on EU infrastructure
with full feature parity — **the same `supabase-js` client keeps working.**
Auth, RLS, storage and PostgREST stay exactly as built. What changes is who
operates the servers.

*Rejected — Nhost.* Incorporated in Sweden, which fixes the corporate-HQ half,
but its managed cloud runs on AWS `eu-central-1`, so the jurisdiction problem
remains. It also swaps PostgREST for Hasura GraphQL, which would mean
rewriting every database call in RECOSA. Worse outcome, far more work.

*Rejected — Appwrite Cloud.* Frankfurt region, but US/Israeli company. Same
questions, and a different data model.

*Rejected — Aiven.* Genuinely European and does managed Postgres, but it is a
database service, not a Supabase replacement: no auth, no storage, no
RLS-over-REST. Would mean building three subsystems RECOSA already has.

*Rejected — rewriting the data layer.* Auth, storage, RLS and PostgREST at
once. Not a pre-beta undertaking, and probably never worth it.

**Consequence:** the app migration and the database migration are one piece of
work on one host, not two projects. That is what makes D-67 achievable before
beta.

### D-69 — The UI is reworked in Streamlit, not rewritten

The interface needs real work, and self-hosting invites the question of why not
rebuild the front end properly while moving.

**Not before beta.** A rewrite is months and puts the beta date into next year.
Self-hosted Streamlit plus a serious UI pass is weeks.

**D-61 is the hedge that makes a later move cheap.** Every compliance verdict
now lives in pure modules with no Streamlit in them — `register.py`,
`obligations.py`, `template_store.py`. A future front end is a rendering job,
not a re-derivation of the rules. That discipline was adopted for testability;
it also happens to be the exit route.

Recorded so the question is not reopened at a bad moment.

---

### D-70 — Document generation filters retrieval by regulation. S34 stays at 31.

*Renumbered from S35 to S34 on 18 September 2026 — see D-96. The number
below is updated; the reasoning is left exactly as written on 8 September.*

Measured 8 Sept 2026, nine queries across four regulations, seven clean.

`retrieve()` filtered on language, country and doc_type but **not on
parent_regulation**, so all six regulations competed on semantic similarity
alone. Collection mix: EU AI Act 38.9%, GDPR 27.3%, NIS2 15.4%, EAA 8.2%,
Consumer Rights 7.4%, ePrivacy 2.8%.

Both failures were NIS2, and neither is a ranking bug:

| Query | Returned | Why |
|---|---|---|
| "What are the incident reporting deadlines?" | 3/3 EU AI Act | Art. 73 AI Act is serious-incident reporting, and the AI Act is 39% of the collection |
| "Do I have to tell anyone if we get hacked?" | 3/3 GDPR | Art. 33 breach notification is a defensible answer to that question as asked |

The third NIS2 query, using NIS2's own vocabulary ("supply chain security
measures for essential entities"), returned 3/3. **NIS2 wins when the language
is distinctive and loses when the concept is shared across three regulations.**
Not a volume problem.

**The two callers need opposite behaviour.**

*Chat* — the ambiguity is real and should be preserved. A client asking about
being hacked may genuinely need the GDPR answer, and returning it is correct.

*Document generation* — there is no ambiguity to resolve. When S29 generates a
NIS2 breach procedure, the regulation is known before the query is sent.
Retrieval was never told, so it guessed, and on the shared concepts it guessed
wrong.

**Adopted:** a `regulations` parameter on `retrieve()` and
`retrieve_from_qdrant()`, defaulting to `None`. Chat is unchanged. Document
generation passes the regulation it is generating for. **Filtered, not
re-ranked** — a NIS2 document must not be able to cite the AI Act at all,
however well the chunk scores. Supplementary guidance is filtered too, since
EDPB and ENISA material carries the regulation it interprets and a NIS2
document pulling EDPB guidance on GDPR is the same error one layer down.

Roughly twenty lines, plus `ensure_payload_indexes()` — `PayloadSchemaType`
was imported and never used, so `parent_regulation` may have had no index and
every filtered query would have scanned.

**S34 is NOT brought forward.** *(True on 8 Sept; reversed on 18 Sept — see
D-96, which brings it forward for different reasons than the ones rejected
below.)* Regulation-aware *allocation* — splitting `top_k` across regulations
by relevance — addresses ranking quality in the genuinely ambiguous chat
case. Different problem, less urgent, and not what gated S28, S29 and S30.

*Rejected:* moving S34 ahead of S28 on the raw 7/9 count. The count measured
the wrong thing. Two sprints of work were avoided by reading why the failures
happened rather than how many there were.

---

### D-71 — The Privacy Policy is Tier 1. No LLM.

The roadmap called S28 "Tier 2, first LLM inserts". It did not need them.

Art. 13 and 14 prescribe the content, and after S26, S26C and S28 part 1 every
prescribed item is structured data: purposes, bases, categories, recipients,
transfers, retention, and where the data came from. **A privacy policy is the
controller register rendered for a public audience** — same source, different
reader.

The evidence pointed the same way. This document went from 30-40% to 80% review
scores by constraining toward fixed structure. The reading is that constraint
produced the gain, and the remaining 20% is more constraint rather than better
prose.

*Consequence:* the first genuine LLM inserts move to **S29** (InfoSec, BCP),
where content varies by organisation rather than by data.

*Rejected:* generating the prose per client. It would reintroduce the review
burden template-first exists to remove, for sections whose wording is
prescribed anyway.

### D-72 — Data subject rights are conditional on the legal basis

Rights are **not universal**, and a template listing them all is wrong:

| Right | Applies when |
|---|---|
| Withdraw consent (Art. 7(3)) | consent is a basis for at least one activity |
| Object (Art. 21) | legitimate interests or public task |
| Portability (Art. 20) | consent or contract, processing automated |
| Access, rectification, restriction | always |
| Erasure (Art. 17) | qualified — not available against a legal obligation |

A policy promising portability of records held under a statutory retention duty
is a promise the client cannot keep, in a published document. Where any
activity relies on legal obligation, the template says plainly that some data
cannot be deleted, that the client will say which and why, and that everything
not caught is deleted.

Implemented as `rights_in_play()` over the activity set — an executable check,
not prose, per the S24 constraint. Verified against five basis combinations.

### D-73 — `data_source` and the Art. 14 disclosure

Nothing in the inventory recorded where personal data came from. Fifteen
vocabularies, none of them this.

Without it every generated policy silently discharges **Art. 13 only** — the
"you gave it to us" case. Wrong for most SMEs: an employee's emergency contact,
a supplier's accounts contact, a referred prospect and a bought list are all
Art. 14, and almost every client has at least one.

Ten codes, `data_source_codes TEXT[]` on `processing_activities`. An array
because one activity routinely holds data from several sources — an HR record
carries data from the employee AND their referees, and both must be
disclosable.

`metadata.art14` marks the nine codes that trigger the disclosure;
`metadata.public` marks the two that also answer Art. 14(2)(f), which asks
specifically whether the source was publicly accessible.

**Empty means NOT RECORDED, never "from the data subject".** Same shape as
D-60: a policy must not assert Art. 13 on the strength of a blank field. The
inventory form says so where a source is missing.

Rendered per activity, as a line under the table and only where it applies. A
column that is empty for four rows in five teaches the reader to ignore it.

### D-75 — Interface language and document languages are different questions

`pages/inventory.py` read:

```
lang = session_state["ui_language"] or client["document_languages"][0]
```

Nothing ever set `ui_language`, so it fell through to the first DOCUMENT
language — and a client whose documents are produced in NL and FR saw their
activity table rendered in Dutch while every label around it was English. The
comment in that file admitted the compromise: the first document language was
"the closest available signal" until a user language column existed.

- **UI language** — what the person reading the screen prefers. One value, per
  user, a profile setting.
- **Document languages** — which languages this client's documents are produced
  in. A list, per client, driven by who the documents are for. *"I want this
  policy in EN and DE" says nothing about what language the person configuring
  it reads.*

`profiles.ui_language`, CHECK-constrained, **defaulting to `en` rather than to
anything derived** — a default borrowed from a different question is how this
went wrong the first time. No selector until S32 provides a profile page, so
it is English for everyone today, which is correct.

*Related defect, same root:* the save handler wrote the legacy `name` column
from `_i18n[_source]`, where `_source` is the first document language with
content. A client who filled NL and left EN empty had their legacy column
overwritten with Dutch, and the activity dropdown — which read that column
directly — showed Dutch. The legacy columns are a FALLBACK, not a copy of
whichever language was typed first: they now prefer English, then their
existing value.

### D-76 — Re-saving confirms a draft translation

The caption says "edit or re-save to confirm". Re-saving did nothing: the
promotion to `human` was conditional on the value having CHANGED, so an
untouched draft stayed a draft however many times it was saved.

Any text in a box at submit is the client's, whether they edited it or not.
The drafting runs after that loop and marks what IT fills as
`machine_unreviewed`, so a fresh draft is not confirmed by the save that
created it — but the next one confirms it, which is what was promised.

### D-74 — Recipients are described by the capacity they act in

The first version told the reader that every named recipient "acts on our
instructions and may not use your data for their own purposes". True of a
processor. **False of a joint controller, about a named company, in a published
notice.**

The role is on `activity_systems`, not on `systems` (S24) — a vendor can be a
processor for one activity and a joint controller for another. Where a vendor
holds both across activities the **stronger role wins**: describing a joint
controller as acting only on instructions is a misstatement, whereas the
reverse is merely incomplete.

The table carries an "in what capacity" column, and a paragraph — conditional
on a non-processor existing — explains that a joint controller has its own
notice and its own responsibilities, and that rights may be exercised against
either party (Art. 26(3)).

*Note:* this publishes the client's role classification to the world. The S24
catalogue ships Google Analytics as processor with the counter-argument
surfaced, and *Fashion ID* (C-40/17) makes the joint-controller reading live
for embedded third-party tags. Higher stakes here than in a register.

### Known gaps, declared rather than hidden

- **Art. 13(2)(e)** — whether providing the data is statutory or contractual,
  and the consequences of not providing it. No field exists.
- **Art. 13(2)(f) / Art. 22** — automated decision-making. No field. Deferred
  with S56.

Both are flagged in the template's FOR COUNSEL block. Inventing a field would
be a placeholder in different clothing.

---

### D-77 — Obligation verdicts have a precedence order

Two evaluators already existed: a profile questionnaire (21 obligations) and
LLM analysis of a document (16). That left most of the catalogue unevaluated,
and one obligation — `gdpr_04`, "DPO appointed if required" — where RECOSA
asked the client a question it could answer from the client record it already
held.

S29 does not add a third parallel verdict. It adds the missing one and imposes
an order on all of them:

| | source | why it outranks the next |
|---|---|---|
| 1 | `derived` | RECOSA computed it from the inventory |
| 2 | `document` | the register says a document is in force |
| 3 | `analysed` | a model read the document and judged it |
| 4 | `declared` | the client answered a question |
| 5 | `none` | nothing recorded |

**Each level is harder to be wrong about than the one below.** A DPA recorded
against every processor system is a fact; a client answering "yes, we have
DPAs" is a claim.

Where a derivation exists, **the profile question should be retired** rather
than both being kept. Two answers to one question is the divergence pattern,
and the point of a source of truth is that there is one.

*A derivation says what the inventory RECORDS, never what is true.* "Every
processor system has a DPA recorded" is a statement about the register — and
it is the statement an auditor wants, because they can check the register
against reality themselves. Every derived verdict therefore carries the
evidence it was computed from.

Two derivations are deliberately conservative. `gdpr_17` never returns
compliant: RECOSA cannot see whether an Art. 26 arrangement exists, and saying
so would assert a document nobody has seen. `gdpr_20` reports coverage and
states outright that whether measures are *appropriate* under Art. 32 is a
judgement it does not make.

### D-78 — The task register derives its state and stores only its history

A task register can hold rows or compute them. Neither alone works.

**Stored rows drift.** A task whose underlying gap was fixed elsewhere — the
translation confirmed, the document adopted, the retention structured — sits
there claiming to be open until something reconciles it. Reconciliation is
where these systems rot.

**Derived rows cannot remember.** Who is working on it, that it was dismissed
and why, that it was found in March and closed in April. That last one is the
entire audit value.

So the open list is **derived from its producers on every read**, and only the
history is stored. A task is open because a producer still reports it, not
because a row says so. When the producer stops, `reconcile()` writes the
closure — *the producer stopping IS the closure* — and that event survives the
task, which was never stored.

`finding_key` is the stable identity of a finding, producer plus subject:
`translation:activity:<uuid>:purpose:fr`. Without it a finding that disappears
and returns cannot be told from a new one, and the history degenerates into
unrelated events. It must contain nothing that changes while the finding is the
same thing — not a name, not a date, not a count.

*Consequence:* a dismissal holds only while the finding is **continuously**
reported. If it disappears and comes back, the dismissal does not carry over —
the situation changed, and a decision about the old finding should not silently
apply to the new one.

*Weakness, recorded rather than hidden:* `readiness()` returns prose, so
`inventory_gaps` builds its key from the message text. Reword a message and the
old finding closes and a new one opens. First thing to replace if `readiness()`
ever returns structured findings.

### D-79 — Not every obligation is answered the same way

Five kinds, resolved per obligation in `response_kind()` — a classification,
not a rendering decision, so it is testable rather than living in the page.

`derived` (7) · `document` (16) · `acknowledge` (3) · `tracked` (0, awaiting
S55) · `statement` (28).

Forcing one shape on all 54 is what makes compliance tools feel like paperwork:
an obligation RECOSA can answer, one that needs a document, and one that needs
a person to confirm they did something are three different questions, and
asking them the same way makes two of them wrong.

An acknowledgement is **a name and a date, or nothing** — enforced by a CHECK,
because an unattributed tick is not evidence of anything. `not_applicable`
requires a reason for the same reason, and both live in the database rather
than the page, since the page is not the only thing that writes there.

**No `infosec_policy`.** Seven of the ten Art. 21(2) areas are already
operational obligations, so the document would be assertions over data RECOSA
does not hold. It becomes worth writing once this register holds a statement
against each of those seven.

---

### D-80 — `incident_response` split into three doc types

It carried **five obligations across two regulations**: `gdpr_06` (breach
notification procedure), and `nis2_01` to `nis2_04` (risk assessment, incident
response plan, Art. 23 reporting, business continuity).

A risk assessment is not an incident response plan and a BCP is neither. The
live consequence was a scoring defect of a shape already in this log: a client
who uploaded an incident response plan **scored as having a business
continuity plan**, because both resolved to the same `doc_type`. The
`"rop"`/`"ropa"` shape, resolved the way S26 resolved that one.

| new doc_type | obligations |
|---|---|
| `incident_response_plan` | nis2_02 |
| `breach_notification_procedure` | gdpr_06, nis2_03 |
| `business_continuity_plan` | nis2_04 |

Free to do because **nothing had ever been generated as `incident_response`** —
no client row carried the code. It stops being free the first time one does.

`incident_response` is **retired, not deleted**: it stays in `DOCUMENT_TYPES`
so a historical row renders a label rather than a bare code, and a new
`RETIRED_DOC_TYPES` set keeps it off the generate menu. Append-only means a
code is never deleted; it does not mean the code stays on the menu.

**`nis2_01` became operational.** A risk assessment is an assessment — threats,
likelihood, impact, treatment decisions — none of which is in the data model
and none of which is prose RECOSA can supply. Closer to S30's DPIA than to
this sprint; the S29 register holds the client's own.

**No `infosec_policy`.** Seven of the ten Art. 21(2) areas are already
operational obligations, so the document would be assertions over data RECOSA
does not hold — a table of contents with "we do access control" underneath. It
becomes worth writing once the S29 register holds a statement against each of
those seven.

### D-81 — Tier 2 inserts are drafted at authoring time, not at render time

Each insert is a column on `clients`, drafted by an LLM once, edited by the
client, then merged like any other field.

**D-43/D-44 extended.** RECOSA supplies a defensible starting point, the client
owns the answer, it is not scored. The only new thing is that the starting
point is drafted rather than hand-authored.

*Rejected — generating prose at render time.* Every regeneration would produce
different text; nothing would be reviewable before it landed in a document; and
a lawyer reviewing a template would be reviewing a shape rather than a
document. **That is the whole of template-first (D-01), and Tier 2 is not a
reason to abandon it — it is a reason to move the LLM one step earlier, to
where a human still sees the output.**

Consequence: `retrieve(regulations=["NIS2"])` runs when DRAFTING. First real
use of the D-70 filter, and the reason it exists.

The drafting prompt forbids inventing capability. A draft that gives a
five-person company a 24/7 security operations centre is worse than a blank
field: the client may not notice, and it becomes a false statement in their own
document. Where something is probably not in place, saying so plainly is the
useful output.

The page stages the draft separately and requires *Use this* before it reaches
the text box. Writing a model's first attempt straight into the client record
would make it their own statement without anyone reading it.

### D-82 — Recovery objectives are minutes on `systems`

RTO (how long it may be down) and RPO (how much work may be lost) as integer
minutes, on `systems` rather than on activities: continuity is a property of
the thing that fails. An activity does not go down; the payroll system does.

Minutes because a continuity plan orders systems by urgency and **cannot sort
prose** — "4 hours", "240 minutes" and "half a day" are one number. Rendered in
the largest whole unit, with singular and plural per language, because "480
minutes" is a figure nobody pictures.

**Zero is meaningful and different from NULL.** An RPO of 0 says no data loss
is acceptable — a demanding requirement, not an unanswered question.

The BCP **lists systems with no objectives**, showing "not set", rather than
omitting them. Dropping them would make the plan look complete while saying
nothing about the systems nobody has thought about, which are the ones most
likely to fail badly. Flagged for counsel: an organisation may prefer that not
to appear in a document an authority might read, and the alternative is a plan
implying coverage it does not have.

### D-83 — The CSIRT is a jurisdiction fact, not a client field

The breach procedure names two recipients under two regimes: the supervisory
authority (GDPR Art. 33) and the CSIRT or competent authority (NIS2 Art. 23).

`csirt_*` sits in the `jurisdiction` vocabulary metadata alongside
`supervisory_authority_*`, same field shape, resolved the same way. Per country
because every Belgian client reports to the same CSIRT — a client column would
mean each of them typing it slightly differently.

A jurisdiction with no CSIRT recorded means the breach procedure will not
generate: `csirt_name` is required, and a procedure that cannot say who to
report to does not discharge Art. 23. **Failing at generation is better than
emitting a placeholder.**

**VERIFY BEFORE BETA.** CCB/CERT.be for Belgium and ANSSI for France are
recorded as correct to the best of available information and have NOT been
confirmed against the authorities' own published guidance. A wrong reporting
address in a procedure read during an incident is a serious failure. Same
standard as D-42 and D-51.

---

### D-84 — Risk catalogues are RECOSA-authored, with attribution deferred

The DPIA and NIS2 risk assessments offer a pick-list rather than a blank box:
15–25 typical risks per regulation, which the client selects from and adds to.

*Preferred but deferred:* deriving them from the CNIL PIA knowledge base and
ENISA's threat taxonomy. That is the stronger statement — "these are the risks
CNIL identifies" carries weight that "these are the risks our tool suggests"
does not — and it is D-51's reasoning applied to a catalogue rather than to a
note.

*Why deferred:* sourcing 40-odd entries against a current published version and
verifying each still says what it said is most of a sprint. The catalogues
would stall S30 rather than be part of it.

**The cost, stated:** the entries are unattributed. A client asking where the
list comes from gets "RECOSA wrote it".

**What keeps the swap cheap:** every entry carries an optional `source` and
`source_ref` in metadata, empty for now, so attribution is filling two fields
per row rather than restructuring a vocabulary — and rows can be attributed one
at a time as they are checked.

Flagged for counsel with the templates.

### D-85 — One assessment engine, two catalogues, two acceptance rules

`nis2_01` became operational in S29A because a risk assessment is an
assessment, not a template. A DPIA is the same shape, and building both
separately would be the divergence pattern.

**Shared:** the register and the workflow. Identify a risk, state likelihood
and severity, record controls, decide whether the residual risk is acceptable,
record who decided and when.

**Not shared — what a risk IS, and what makes it acceptable:**

| | DPIA (Art. 35) | NIS2 (Art. 21(2)(a)) |
|---|---|---|
| risk to | rights and freedoms of natural persons | network and information systems |
| if unacceptable | **Art. 36 prior consultation before processing begins** | a management decision |

A cloud outage is a serious NIS2 risk and barely a DPIA risk; intrusive but
lawful profiling is the reverse.

**The failure to guard against** is a generic "risk" object serving both by
being vague about which harm it measures. That is how a DPIA ends up reading
like an IT risk register — the commonest way DPIAs are done badly, and the
thing an authority spots first.

**A high residual risk does not block generation.** A DPIA recording an
unacceptable residual risk is exactly the document Art. 36 expects to exist;
refusing to produce it would withhold the artefact the law asks for at the
moment it matters most. Instead the document states the consultation
requirement near the top, the generation screen repeats it, and it becomes a
task in the S29 register — which is what stops it being a warning nobody read.

*Also rejected:* a risk scoring model. Likelihood times severity produces a
number that looks objective and is not. The register keeps both dimensions and
a person decides.

---

### D-86 — Client-authored text is per-language from its FIRST migration

S26C made activity name and purpose per-language. S29A shipped the five Tier 2
inserts as single-language `TEXT` one sprint later, and a generated French
incident response plan carried four English paragraphs under French headings.

Worse than the original defect, not better: a mistranslated activity name is
awkward, a containment procedure in the wrong language is read at 2am by
someone acting on it.

Corrected to JSONB keyed by language, with `insert_translation_status` for
provenance and drafting per language — the same pattern, applied a sprint late.

**The rule, as a check rather than a memory:** any column holding text a client
writes, which reaches a generated document, is `*_i18n JSONB` from the
migration that creates it. Not TEXT-now-JSONB-later. The expensive part is
never the column — it is ending up with text whose language nobody recorded,
which is what both S26C and this had to unpick.

Three instances now: activity name and purpose, `systems.purpose`, and the
NIS2 inserts.

---

### D-87 — `gdpr_10` and `nis2_01` become document obligations

Both were `operational` because no document existed to point at. One does now,
so the `kind` changes. The id and article do not, so no client data is
orphaned.

**Consequence, and it is visible:** a client with no DPIA now shows a document
gap where they previously showed an operational one, and the count of document
obligations moves from 15 to 17. More honest, and the number will drop.

The general rule this makes explicit: `kind: operational` sometimes means "this
is an act, not an artefact" (`nis2_11`, registration with an authority) and
sometimes means "we have nothing to produce for it yet". The second is a
temporary state, and the catalogue should not leave the two looking alike —
when a document arrives, the obligation is repointed.

### D-88 — Likelihood and severity are a pair, never a score

A four-level scale on each, kept separate and rendered as "Maximum / Limited"
rather than multiplied.

Likelihood × severity produces a number that looks objective and is not. A 1×4
and a 4×1 share a product and are opposite situations — rare and catastrophic
against constant and trivial — and they demand entirely different responses. A
score hides which one you have.

Four levels rather than three or five: three collapses everything to "medium",
five invites false precision about the difference between 2 and 3.

*Also:* an item with no residual assessment counts as UNRESOLVED, never as
acceptable. A risk nobody finished assessing is not a risk that was found
acceptable, and the Art. 36 conclusion says it cannot be drawn until they are.

### D-89 — `materiality` is about template CHANGES, not about obligation

Misread during S30 and worth recording because the name invites it.

`minor` / `recommended` / `required` describe **how much a change to this
template matters** to clients already holding a copy. They do not describe
whether the document is obligatory — a DPIA is required only where the Art. 35
triggers fire, and that is decided by the trigger rules, never by a field on
the template.

The seed rejected an invented `conditional` value, which is the constraint
working. The comment in `template_seed_dpia.py` now says what the field means,
because the next author will read the name and assume the same thing.

### D-90 — S33 ships two tiers, not all four named in the commercial model
*S33.*

`profiles.subscription_tier` is `professional` or `advisory` only, a CHECK
constraint enforcing it. The commercial model (section 6) names Starter,
Professional and Enterprise as priced plans, with Advisory as a separate
multi-client capability — but that model is not effective until S45/S46
exist, and neither Starter nor Enterprise has any behavioural difference in
the codebase today. Adding them to the constraint now would be gating on
tiers nothing checks yet, the same shape D-03 warns against for reference
data: inventing structure ahead of the thing that needs it.

*Rejected:* seeding all four names now, disabled. Two of them would sit in
the database meaning nothing, which is a worse trap than adding them later
when S45/S46 give them a first real gate to check.

Extend `SUBSCRIPTION_TIERS` and the CHECK constraint together, in the same
migration that gives Starter or Enterprise their first real behavioural
difference.

### D-91 — Downgrade is guarded at the write; self-serve upgrade is not guarded at all
*S33.*

`set_user_tier()` refuses Advisory → Professional while the account holds
more than one client, checked inside `database.py` itself and not only
disabled in a page — the same reasoning as D-62, the status guard lives in
the store. Any future caller, not only the two pages built this sprint, is
bound by it.

Upgrade carries no such check: Professional's shape is a strict subset of
what Advisory allows, so gaining room can never invalidate anything already
recorded. It is exposed as a self-serve button on the Profile page,
deliberately — this is a revenue action, and every point of friction on it
is a lost upgrade.

Downgrade stays admin/support-only, for two independent reasons:

1. **Business** — a downgrade should be a conversation, not a button. Easy
   self-serve downgrade on a paid feature is a discount nobody configured.
2. **Technical** — Professional has no client selector anywhere in the app;
   every single-client page assumes exactly one, via `.single()` or
   `clients[0]`. An account with several clients downgraded silently would
   need one chosen to survive, and nothing in the product knows which one
   the client would pick. Refusing is the only answer that does not guess.

**Multi-user turned out not to need a guard here after all (S38,
D-103).** `workspace_members` is keyed by `client_id`, not by the
owner's tier — a Professional account's one client can carry team
members exactly like an Advisory account's can (the sprint is called
"Multi-user for Professional" for a reason; D-90's own reasoning
against gating capabilities nothing prices yet applies here too).
Downgrading Advisory → Professional neither creates nor removes a
membership row, so there was nothing for this function to check once
S38 actually shipped.

### D-92 — A tier-gated control stays visible and clickable; a dialog explains the limit, never a disabled button
*S33.*

New shared module `tier_gates.py`. A control blocked by tier is not hidden
and not disabled — it stays on the page, and clicking it opens an
`@st.dialog` naming the limit and linking to the upgrade path, instead of
performing the gated action.

*Rejected — disabling the control.* A greyed-out button with no explanation
reads as broken, not as "upgrade to use this". The control has to stay
reachable, and clickable, for the upsell to ever be seen — the moment
someone hits a limit is the moment they are most likely to act on it, and a
disabled control throws that moment away.

First gate: `client_limit_reached()`, applied at both existing "New client"
entry points — the Chat sidebar expander and the Profile page. Built as a
pattern deliberately, not a one-off: the next tier-gated feature is a new
check function plus a call to the existing `upsell_dialog()`, nothing about
the mechanism changes.

### D-93 — `pages_admin/users.py` is the only writer of `profiles.role`
*S33.*

Every admin account until now was made one by hand, directly in the
database — there was no other way, and no code path had ever set the
column. `set_user_role()` is now that path, and the only one.

The page disables the role control when the selected account is the
logged-in admin's own. There is exactly one admin account in the database
today, and a self-demotion here has no in-code way back to restore it.

### D-94 — Password change goes through `auth.py`'s session client, not `database.py`'s
*S33.*

`client.auth.update_user()` requires a full Supabase auth session, set via
`client.auth.set_session()`. `database.py`'s own `get_supabase()` only calls
`client.postgrest.auth(token)` — a bearer token for RLS, not an auth
session — and raises `AuthSessionMissingError` if used for this, confirmed
against the installed `supabase_auth` source rather than assumed.

`change_password()` lives in `auth.py` for exactly that reason, against
`auth.py`'s own session-bearing client. Recorded because the two modules'
`get_supabase()` look interchangeable from the call site and are not — the
next feature needing `client.auth.*` will hit the same wall.

### D-95 — S32 ships as a Streamlit UX pass, not a rewrite
*S32.*

Delivered as: short-TTL caching on hot Supabase reads across Dashboard,
Obligations and the rest; `st.fragment` to stop full-page reruns on Alerts
and the NIS2 scope save; RECOSA branding replacing COMPLAI on every
client-facing surface; and a list-plus-detail pattern applied across the
Obligations to-do list, the GDPR/NIS2/EU AI Act registers and the Risk
register — each converging on the same shape, a summary table with real
per-row actions (`ButtonColumn` Fix it / Dismiss, collapsing to a "⋮" menu
below a width threshold rather than fighting Streamlit for two inline
buttons) plus one detail panel for the selected row.

Exactly D-69's scope: real UX work, done inside Streamlit, not a front-end
rewrite. No React, no separate SPA — the constraint that kept this cheap
enough to ship before beta. S63 is where that constraint gets revisited, not
this sprint.

### D-96 — Chat retrieval quality moves ahead of the beta gate; S34 and S35 swap
*18 September 2026.*

Chat retrieval quality (D-70's metadata-filtering → query-decomposition →
hybrid sequence) was S35, scheduled after the beta gate. It becomes **S34**,
moved ahead of it. GDPR deletion + session hardening was S34, the gate
itself. It becomes **S35** and stays the gate — simply reached one sprint
later than before.

**This reverses D-70's own call.** D-70, 8 September: *"S35 is NOT brought
forward... different problem, less urgent, and not what gated S28, S29 and
S30."* That reasoning is left standing in D-70 rather than edited, because it
was correct for the question it was answering at the time — whether raw
7/9 retrieval accuracy justified jumping the queue ahead of three sprints
that were about to ship. It did not, and D-70's `regulations` filter fixed
document generation's half of the problem without needing to.

**What changed since 8 September, and why the same sprint is now worth
moving:** S28, S29, S29A and S30 have shipped, and so has S32 and S33 — the
list D-70 was protecting is empty except S31, which nothing in S34
depends on. And retrieval quality is client-facing in a way session
hardening is not: a client asking a NIS2 question and getting a defensible
but wrong GDPR answer notices before beta even opens, whereas a session
hardening gap does not surface until something goes looking for it. With
the queue clear, the cheaper and more visible fix goes first.

*Rejected — leaving S35 as the gate and doing retrieval quality after beta,
unchanged.* Was the default until this session. Revisited on request, not
because D-70 was wrong, but because the conditions D-70 reasoned about no
longer hold.

Mechanically a straight swap, not a cascade: only S34 and S35 change
identity. S36 onward already followed immediately after the old S35 in
sequence, so nothing below moves, and no other sprint's number changes as a
side effect.

### D-97 — `applies_from` for Annex III is deliberately two dates, not one
*18 September 2026.*

`chat.py`'s system prompt collapsed Annex III into a single date — "applies
from August 2, 2026" — tracked as a client-visible bug in section 7 since
before this session. Fixing it surfaced that the obligations catalogue
itself is more precise than the bug report assumed: `ai_11` (assess and
document whether a system is in scope) deliberately keeps
`applies_from: "2026-08-02"`, and only `ai_12`/`ai_13`/`ai_14` (the
substantive Art. 26 deployer duties — human oversight, logging, informing
workers) carry `applies_from: "2027-12-02"`. `ai_11`'s own description
already explains why: the duties bind later, but the assessment lead time
is substantial, so the prep work belongs now.

The bug was the prompt flattening a deliberate two-date model into one
wrong date, not the catalogue being wrong. Fixed by stating both halves in
the prompt rather than by moving `ai_11`'s date to match the others, which
would have deleted the actual distinction the catalogue was drawing.

**General shape, worth naming:** a "client-visible wrong answer" bug report
is a claim about the SYMPTOM, not a diagnosis. It correctly said the client
saw a wrong date. It did not correctly say why — verifying against
`obligations.py` directly, rather than fixing to the assumption in the bug
note, is what caught the difference.

### D-98 — The Belgian DPA cookie-retention citation is half right, and the code already knew which half
*18 September 2026.*

`database.py`'s `SUPERSEDED_RETENTION_YEARS` comment carried two separate
claims, only one of which had ever been checked: that the Belgian DPA
expects dated, version-numbered cookie policies with previous versions
retained, and that five years is a defensible figure for how long. Primary
sources, read directly rather than summarised secondhand:

- **Autorité de protection des données / Gegevensbeschermingsautoriteit**,
  *Check-list cookies* (`autoriteprotectiondonnees.be/publications/
  checklist-cookies.pdf`), under "Responsabilité": *"je conserve les
  versions précédentes de ma politique en matière de cookies, j'indique une
  date et un numéro de version dans ma politique en matière de cookies"* —
  retain previous versions, dated and version-numbered. **Confirmed,
  word for word.**
- The same checklist item footnotes CNIL's recommendation (Délibération
  n° 2020-092, point 48, "S'agissant de la preuve de validité du
  consentement") for further detail. Point 48 lists four non-exclusive ways
  to **evidence** that consent was validly collected — escrowed or
  publicly-hashed code versions, timestamped screenshots per site version,
  third-party audits, CMP configuration records kept by the vendor — and
  states no retention period for any of them.
- Neither document contains a five-year figure anywhere. The only durations
  either states are unrelated: 6 months for consent-choice cookies (both
  documents), and 13/25 months for exempted audience-measurement trackers
  (CNIL only).

**So: the practice is correctly attributed. The duration never was.** The
existing comment already said this honestly — "a risk-management working
figure... not asserted as law" (D-50, D-51) — which was the right call
without yet having the primary source to know it was right. Nothing in the
code changes; `SUPERSEDED_RETENTION_YEARS` stays a configurable RECOSA
policy default, not a cited legal minimum. What changes is that the "verify
before beta" flag is now closed instead of open, and the comment cites what
was actually checked rather than what was merely reported.

**Same shape as D-97, back to back.** A tracked open item's own framing
("the Belgian DPA is reported to expect...") was a fair statement of what
was unverified, and turned out to be exactly half true on inspection —
correct about the obligation, silent on the number. Worth naming as a
pattern: two "unverified legal claim" items in one session, both resolved
by reading the actual primary text instead of trusting the paraphrase that
had been carried in this log, and both turned out more precise than the
open item itself assumed.

### D-99 — `check_client_target_markets()` called `invalid_reference_codes()` with the wrong argument order, silently blocking every second client an account ever tried to add
*18 September 2026.*

Found while adding three test clients to the `creagent` account for tier
testing, not by code review — the insert failed with `function
invalid_reference_codes(unknown, text[]) does not exist`.

The trigger (`check_client_target_markets`, fires on every `clients`
insert/update) called:

```sql
invalid_reference_codes('jurisdiction', ARRAY(...))
```

The actual function signature is `invalid_reference_codes(p_codes text[],
p_type text, p_scope uuid)` — codes first, then type, then a required
workspace-scope argument the trigger never supplied at all. Confirmed via
`pg_get_functiondef` on both sides rather than guessed. `p_scope` scopes a
reference code to a workspace's own custom vocabulary (`reference_values.
workspace_id`) — a concept S47/S51 will give meaning to; today every real
row has `workspace_id IS NULL`, so `NULL` is the correct value until then.

**This was not a theoretical risk.** `create_client_record()` in
`database.py` never sets `target_markets` on insert, relying on its column
default — which is non-empty, so the trigger's early-return guard
(`array_length(...) IS NULL`) never fires and the broken call runs on
every single client creation. Since no account had ever actually completed
a *second* client creation in production before this session (S33's
tier-gating work this session tested only the gated-state UI, never a real
submission through to success), the bug had been live and undetected since
whichever migration last touched either function's signature.

**Fixed** by reordering the arguments and supplying `NULL` for `p_scope`,
applied as a migration, then verified by successfully inserting three
clients that had failed moments earlier with the old function.

**General shape:** the same drift D-65 and D-97 already named in this log
— two things that agree today because nobody has exercised the path where
they wouldn't. A trigger calling a helper function is exactly the kind of
call site `obligations.py`'s own single-source-of-truth discipline (D-02)
doesn't reach, because it is SQL, not something `grep` across the Python
tree finds. Worth remembering when a function's signature changes: check
`pg_proc` for what else calls it, not just the Python call sites.

### D-100 — The beta gate widens to four sprints, by request, not by discovery
*21 September 2026.*

Every renumbering before this one was triggered by finding something —
a scheduling accident (letter suffixes), a live bug (S47), a call that
turned out cheaper than assumed (S34/S35). This one is different: priorities
changed, and the ask was to make the sprint numbers say so.

**Adopted:** S38 (multi-user for Professional, was S37) and a new S37
(subscribing and basic onboarding) both move ahead of S40 (the gate
itself, was S35) and S39 (infrastructure migration, was S31). Beta now
waits on four sprints instead of two.

**What this does not change:** the gate's own requirement. S40 is still
the only sprint that *is* the beta gate — GDPR deletion and session
hardening, unchanged in scope. What changes is that S37 and S38 are now
positioned to ship first, so by the time S40 closes, they will already be
done rather than sitting unscheduled below it.

**Why a new sprint rather than folding into an existing one.** S37 was
checked against S46 (billing, was S43) and S48 (onboarding redesign, was
S44) before being added — neither covers signup and plan selection. S46's
own written scope is metering and pricing rules; S48 is explicitly
*"auto-detection layer only"*, which presupposes a baseline onboarding
that does not exist. Confirmed directly against the codebase rather than
assumed: "onboarding" appears nowhere in the app today except as a
support-ticket category label. S37 is the missing baseline; S48 is what
later makes it smarter.

**S37 excludes real payment processing on purpose.** Signup and plan
selection only — a client can pick Professional or Advisory the same way
S33 already lets an admin assign it, without Stripe existing yet. Keeping
payment processing at S46 means S37 does not have to wait on billing
infrastructure that is not otherwise due until well after beta.

*Rejected — leaving the gate at two sprints and treating S37/S38 as
parallel, non-blocking work.* Was on the table as the reading that changes
the least. Explicitly not what was asked: the request was for beta to
actually wait on these two, not merely for them to be numbered near the
gate while shipping on their own schedule.

---

### D-101 — S36 shipped the day it was scope-locked, and its own premise was wrong

*21 September 2026.*

`template_updates_available()` was added to `tasks.py` as its sixth
producer, exactly as the scope lock specified: joins each in-force
`client_documents` row against the current in-force
`document_template_versions` row for the same doc_type + language,
severity gated by `materiality` (minor silent, recommended `OPEN`,
required `DUE` dated to the new revision's `effective_from`). Verified
against a fixture script reproducing the scope lock's own written test
scenarios, then wired into `pages/obligations.py` and checked live.

**The live check found the scope lock's central assumption was false.**
It stated *"`client_documents.source_revision` is already stamped at
generation and carried through adoption and supersession (S27) —
confirmed via the live schema, not assumed."* The live schema was
checked again during verification, and every in-force document for the
one real multi-document client in production had `source_revision: NULL`
— including documents generated well after S25 shipped. Reading the
write path explains why: `save_document_with_files()` received
`template_version_id` and stamped it on the `documents` table, but never
forwarded either `template_version_id` or `source_revision` into the
`register_client_document()` call that writes the row S36 actually
reads. `source_revision` was not even a parameter on that function. The
comparison this whole sprint exists to make would have run against NULL
forever, on every client, silently — no error, just zero findings,
indistinguishable from "everyone is current."

**Fixed as part of this sprint, not deferred.** Added `source_revision`
to `save_document_with_files()`'s signature and threaded both it and the
already-broken `template_version_id` through to
`register_client_document()`. Confirmed live: a freshly generated
Privacy Policy draft stamped `source_revision: 1` where every prior row
for that client read NULL, then the verification draft was discarded
the same way `pages/documents.py`'s own "Delete draft" button does
(row, storage objects, and the `draft_deleted` audit event), so nothing
was left behind in production beyond the fix itself.

**Why this belongs in D-101 and not silently folded into the S36 commit
message.** The scope lock's whole cost argument — *"cheaper than the
one-liner suggests... most of what S36 needs already exists, just not
wired together"* — rested on this field being live. It was not. Anyone
reading the scope lock later without this entry would reasonably expect
the producer to have real data to compare against from day one.

---

### D-102 — Signup gets a plan choice, and no code had ever written a `profiles` row

*21 September 2026.*

S37 shipped the day after the renumbering that created it (D-100):
`auth.py`'s signup tab now asks Professional or Advisory (D-90's two
real tiers, not the commercial model's unbuilt Starter/Enterprise), and
a new `database.create_user_profile()` upserts the choice on successful
`sign_up()`. A new zero-client welcome screen in `app.py`, inserted once
before `st.navigation` builds, replaces the dead end every client-scoped
page — Chat included — hits today with nothing but `st.info` +
`st.stop()`; it reuses `create_client_record()` and the same fields
`chat.py` and `profile.py` already duplicate for their own "New client"
forms, with a session-only "skip for now" so an Advisory account isn't
forced through it.

**A second dependency bug, in the same shape as S36's.** Before wiring
the plan choice anywhere, the write target was checked directly: grepped
the repo for `.table("profiles").insert`/`.upsert` — zero hits, no DB
trigger checked in either. Confirmed against the live database rather
than assumed: the one real account's `profiles` row (`created_at`
2026-06-16) postdates its `auth.users` row (`created_at` 2026-06-10) by
six days, meaning it was made by hand — exactly what D-93 already said
about how the one admin account came to exist, just not previously
connected to "and therefore nothing has ever inserted this row through
the app." Every read already tolerates a missing row
(`get_user_profile()` returns `{}` on error; every caller does
`profile.get("subscription_tier") or "professional"`), which is why nothing
had visibly broken. `create_user_profile()` is now the first and only
writer.

**Verified live, then cleaned up.** Signed up one Advisory and one
Professional test account against production (`+s37test1`/`+s37test2`
on the real account's own address), confirmed each through the admin
API since email confirmation is enabled and this session has no inbox
access, and logged in as each. Advisory: the chosen tier landed in
`profiles` correctly; creating a client from the welcome screen
required explicitly clearing `cached_reads.load_clients`'s cache
(20s TTL, deliberately not invalidated on most write paths per that
module's own docstring) so the very next rerun saw it rather than
looping the same empty state for up to 20 more seconds. Professional:
skip landed cleanly on Chat's own unchanged empty state. Both test
accounts, and the one test client, were deleted afterward the same way
S36's verification draft was — the production database holds exactly
the one real account it held before this sprint.

---

### D-103 — Multi-user for Professional, and the two RLS bugs found before any real account hit them

*21 September 2026.*

S38 shipped the same day it was scope-decided (the user chose the full
option in an explicit scope-depth question — see the plan record for
that turn): a `workspace_members` table, and RLS rewritten across every
client-owned table (`has_client_access(_client_id, _row_user_id)`,
applied through the Supabase MCP server's `execute_sql`/`apply_migration`
— this session's first use of that server, since S36/S37 needed no
schema changes). An owner invites by email from a new Team section on
the Profile page; an existing account gets active access immediately,
a not-yet-existing one is recorded by email alone and claimed
automatically on first login (`claim_pending_invites`, wired into
`app.py` ahead of S37's zero-client gate — a claimed member must not be
told to create their own first client).

**Ground truth, not assumption, for once possible directly.** Earlier
sprints could only infer RLS policy text from app behaviour, because
nothing in this repo shows it and there was no way to query it. The
Supabase MCP server's `execute_sql` reads `pg_policies` directly —
confirmed every existing policy really was the assumed
`auth.uid() = user_id`, confirmed every client-owned table already
carried `client_id`, found the existing `is_admin_user()` convention to
match for the new `has_client_access()`.

**Bug 1 — UPDATE re-pinned authorship and silently rejected every
cross-authorship edit.** First-draft policies used
`has_client_access(client_id, user_id) AND user_id = auth.uid()` for
both INSERT and UPDATE's `WITH CHECK`, reasoning that a written row
should always be honestly attributed. True for INSERT — false for
UPDATE, since no app code re-stamps `user_id` on an edit; it stays
whoever originally created the row. A member editing something the
owner wrote would then fail `WITH CHECK` (their `auth.uid()` next to the
owner's unchanged `user_id`) on every single UPDATE, silently. Caught
before any live test by re-reading `risk_store.py`'s `save_item()` and
noticing its UPDATE path never touches `user_id`. Fixed: the authorship
pin stays on INSERT only.

**Bug 2 — `clients`' own policies self-referenced `clients`, and
`INSERT ... RETURNING` (which PostgREST always does) couldn't see its
own new row through it.** `has_client_access(id, user_id)` used on
`clients`' SELECT/UPDATE policies queries `clients` itself — the one
self-referencing case in the whole migration, every other table's
policy queries `clients` from a *different* table. Live-tested first
via direct SQL impersonation (`set local role authenticated; set local
request.jwt.claims`) before trusting the browser: `INSERT ... RETURNING`
failed with a bare `42501` for every account, including a brand-new
owner creating their very first client — a global regression, not a
multi-user edge case. A naive fix (inlining the same self-reference
without the function) produced *infinite recursion* instead
(`clients` → `workspace_members`'s own SELECT policy → `clients` again),
which is what the `SECURITY DEFINER` wrapping had been silently
protecting against the whole time. Real fix: `clients`' ownership check
goes back to a plain `auth.uid() = user_id` column comparison (nothing
to fail to see), and the membership half calls a new `is_client_member()`
that touches only `workspace_members`, never `clients` — no cycle, no
self-reference, nothing for `RETURNING` to trip on.

**The app-layer half turned out bigger than scoped.** Every read across
`database.py`, `inventory_store.py`, `obligation_store.py`,
`risk_store.py`, `gap_assessment.py` and several pages filtered
client-scoped data by the *current session's* `user_id` in addition to
`client_id` — correct for an owner (session `user_id` always matches
what they wrote) and silently empty for a member (never matches what a
co-worker wrote). This was flagged to the user *before* they chose the
full option, not discovered partway through: the scope-depth question
explicitly said RLS alone would not be enough. Dropped throughout,
`client_id` (or, on the handful of nullable-`client_id` tables covering
the Advisory external-company path, an explicit per-client/per-user
branch) doing the filtering, RLS doing the access control. New
`database.load_accessible_clients()` (owned + member-of, role-labelled)
feeds the client pickers on Chat, the Profile page and
`active_client.py`'s shared selector; `load_clients()` stays owned-only
on purpose — `tier_gates.client_limit_reached()` must never count access
it did not grant.

**Four pages had their own independent, owned-only client-resolution
logic instead of going through `active_client.py`'s shared helper** —
`inventory.py`, `documents.py`, `support.py`, `audit.py`. Found only by
live-testing the member account against every page rather than trusting
the earlier sweep's page-by-page reasoning: `inventory.py`'s own version
told a workspace member with real, granted access to "create a client
profile" first, discovered by literally clicking through as that
account. `inventory.py`'s copy is now deleted in favour of calling
`get_active_client()`, matching that module's own stated reason for
existing; the other three kept their bespoke shape (documents.py's mode
radio, support.py's optional-client ticket scoping, audit.py's optional
audit-client link) but source the client list from
`load_accessible_clients()` now.

**Verified live against production**, not simulated: four disposable
`+alias` accounts (owner, an existing-account invite, a not-yet-signed-
up invite, an uninvited outsider). Owner created a client — the exact
operation Bug 2 broke — then invited the second account by email
(active immediately) and a third, unregistered address (recorded
pending). The member logged in, landed in normal nav with the client
labelled "Member" — not S37's zero-client welcome screen — added a
system to the shared inventory, and the owner saw it, correctly
attributed to the member's own `user_id`. The outsider account, given
the exact client id directly, got zero rows back on every table and a
`42501` on an attempted write — the negative test that actually matters
for an RLS change. The pending invite's target account was then
created, logged in, and claimed automatically. The owner removed the
member from the Team page; the ex-member's next simulated request for
that client returned nothing. All four accounts and every row they
touched — including the mid-session RLS-debugging rows inserted
directly via SQL — were deleted afterward; `get_advisors(type=
"security")` was re-run after every corrective migration and stayed
clean throughout.

---

### D-104 — Audit rate-limiting, delivered out of its documented position, protecting a flow that turns out to be unreachable

*21 September 2026.*

S41 was asked for directly, out of order — scheduled After beta (see the
roadmap table), delivered before S39. Recorded the same way S47's
out-of-position delivery was: the roadmap position is left as originally
written, since it records the plan at the time it was made, not a claim
to edit away once reality moves faster.

**What shipped.** `pages/audit.py`'s existing `check_email_domain_used()`
blocks a second anonymous audit for the same email domain, forever, but
is keyed entirely on attacker-supplied input — rotating the domain, or
supplying someone else's to spam their inbox (the email is never
verified as belonging to the sender), costs nothing. A new
`check_ip_rate_limited()` adds an independent second layer: at most
`AUDIT_IP_LIMIT` (default 3) anonymous audits per IP per
`AUDIT_IP_WINDOW_HOURS` (default 24), both env-var configurable — same
convention `SUPERSEDED_RETENTION_YEARS` already uses in `database.py`.
IP comes from `st.context.ip_address`, present in this Streamlit version
(1.61.1, confirmed directly) and unused anywhere in this codebase until
now. A new `audits.ip_address` column (migration via the Supabase MCP
server, same mechanism S38 used) captures it on every audit, gated only
on the anonymous path — the authenticated flow stays deliberately
unlimited, unchanged. Unknown IP fails open, since this is additive to
the domain check, not a replacement for it.

**Found, not introduced: the flow this protects is not reachable.**
`app.py` gates every page behind `is_logged_in()` before `st.navigation`
even builds — including `/audit`. The "Free Website Compliance Audit...
no registration required" anonymous path `pages/audit.py` still carries
is therefore dead code in the live app today, reachable only once logged
in, where it is not the anonymous flow at all. Not fixed here: whether
the public flow should be reachable — behind the main app, behind a
separate route, embedded on the marketing site, or intentionally gated
during the pre-beta window per D-100's *"the exposure window before beta
is test accounts only"* — is a real product and security decision, not
something to resolve silently while adding rate-limiting to code that
happened to still be sitting there.

**Verification split between what this sandbox can and cannot do.** The
rate-limit query itself was run directly against production, matching
`check_ip_rate_limited()`'s exact shape: three anonymous rows on one IP
across three different domains correctly tripped the limit (proving
independence from the domain check, which those three domains would
individually have passed), a second IP in the same window did not, and
a missing IP correctly failed open. `st.context.ip_address`'s wiring
into `save_audit()` was confirmed reachable via the authenticated flow,
logged in as a disposable test account — but an actual end-to-end
crawl could not be run: this sandbox has no outbound DNS or internet
access at all (`Invoke-WebRequest` to a public domain fails to resolve),
unrelated to this change and not something fixable from here. The test
account and every row it touched were deleted afterward.

---

### D-105 — Domain verification, a genuine cross-field bug found while building it, and S44 stays what it already was

*22 September 2026.*

S43 shipped the same day it was asked for, out of its After-beta
position, the same way S41 did — see D-104's reasoning, unchanged here.

**What shipped.** `domains_match(email_domain, site_domain)`: the
requester's email must be at the audited site's own domain, or the two
must be subdomain-related in either direction, checked before any
database query. Without it, `pages/audit.py`'s free scanner had no
concept that the requester and the site being audited were supposed to
be related at all — any real professional email could audit any site on
the internet. The existing one-time-forever reuse block
(`check_email_domain_used`) was keyed on the *requester's* domain, not
the site's, which is a second, independent hole the first fix doesn't
close by itself: two different people at two different companies could
each request a free audit of the same third site, repeatedly, since
nothing tied "already used" to what was actually being audited. Renamed
to `check_site_domain_used` and re-keyed to the site's domain — once
domain-match holds, that is both the correct anti-abuse key and a real
per-site rerun limit, for free, with no new mechanism.

**A real, pre-existing bug found while wiring the new `site_domain`
column in.** The authenticated flow already computed
`extract_domain(website_url)` — the *site's* domain — but stored it
under a variable named `email_domain` and passed it straight into
`save_audit()`'s `email_domain` parameter. `audits.email_domain` has
therefore never actually held a logged-in user's real email domain;
it held whichever site they audited, mislabelled. Not a bug this
sprint introduced, but the exact kind of cross-field confusion S43
exists to prevent, so it was fixed in the same pass: both domains are
now computed and stored under their own, correctly named columns.

**S44 does NOT become "compliance heartbeat."** Discussed and
explicitly declined in the same conversation that scoped S43: what
"tell the client this is outdated, be careful, on a schedule" actually
already names is S62 (Compliance heartbeat), which has its own full,
separate scope lock — legal holds, retention dates, stale drafts,
training expiry, consistency findings, none of which involve
re-crawling a website. S44 as positioned (After beta, depending on
S43) stays what the roadmap already had it as: periodic re-runs of the
free website scanner against a domain that has already passed S43's
verification. The two are not merged; S62 is not renumbered.

**S42 stays unscoped, on purpose.** Investigated in the same
conversation — `send_audit_report()` already handles delivery for the
anonymous flow, so "email delivery" as literally named has little left
to build. The real gap found instead was `update_audit_path()` (see
above), which S43 changes the shape of (a `site_domain`-keyed lookup
now makes at least as much sense as an `email_domain`-keyed one) — so
finishing S42's scope was deliberately left until after S43 landed
rather than locked in first and rewritten immediately after.

**Verification**: `domains_match()` run against a battery of cases —
exact match, subdomain each direction, an outright mismatch, and a
deliberate near-miss (`notacme.com` must not match `acme.com` on a
naive substring check) — all correct. `check_site_domain_used()` run
directly against production with the same shape as the real function:
empty before any row, `True` after one, unaffected by an unrelated
domain. As with S41, the live crawl itself could not be exercised
end-to-end in this sandbox (no outbound internet); every test row was
deleted afterward.

---

### D-106 — Scheduled recurring audits: the first real cron path in the app-facing product, and the no-internet finding didn't hold this time

*22 September 2026.*

S44 shipped the same day it was asked for, out of its After-beta
position — third sprint in a row to do that (S41, S43, now this one),
same reasoning as D-104/D-105 each time: not a found error, the roadmap
position is left as written.

**The actual problem, solved before any feature code.** Everything this
session has built so far runs inside a live Streamlit request.
Recurring audits cannot — they have to fire on a schedule with nobody
watching. Rather than invent a mechanism, read `monitor.py` and
`monitor_marketing.py` in full first: both are real, working GitHub
Actions cron scripts already in this repo (`regulatory_monitoring.yml`
runs them daily), and `cached_reads.py`'s own docstring already explains
why the codebase is split the way it is — kept out of `database.py`
"because that module is imported by the GitHub Actions cron scripts...
and must stay import-safe without pulling in Streamlit." `monitor_audits.py`
follows that exact skeleton: only `get_supabase_admin()`-backed
`database.py` functions, `print()` for every log line, `monitor_runs`
for structured tracking, per-item try/except-and-continue.

**That research surfaced the actual blocker.** `domains_match()`,
`check_site_domain_used()`, `check_ip_rate_limited()` and `save_audit()`
— S41/S43's work — all lived inside `pages/audit.py`, which imports
`streamlit` and runs UI code at import time. A cron script cannot import
that file at all, full stop. All four moved into `database.py`.
`save_audit()`'s failure path had a direct `st.warning(...)` call, which
would crash a Streamlit-free cron process outright; changed to `print()`,
matching every other cron-shared function in this codebase, at the
accepted cost that a save failure becomes a server-log line instead of a
UI toast for the two existing flows (which already tolerate a `None`
return and never depended on the toast itself as a signal). The same
problem existed, unnoticed until this sprint needed to call them from
cron, in two more *already-shipped* functions this new script also
calls directly: `upload_file()` and `update_audit_path()`, both using
`_st().warning(...)` in their except blocks — fixed the same way, same
reasoning.

**Closes part of S42's gap, not all of it.** `update_audit_path()` being
imported but never called was found during S43 (D-105) as S42's real
remaining scope. `monitor_audits.py` calls it correctly for every
scheduled run — but the two *existing* flows (logged-in ad-hoc audit,
anonymous free audit) still don't. Deliberately not retrofitted in this
pass; that stays S42's own, still-open item.

**Design confirmed with the user before building**: the subscribe opt-in
lives on the authenticated flow only, not the anonymous one — the
anonymous flow is still unreachable through `app.py` (D-104), so wiring
a subscribe button into it now would be both untestable and a separate
decision from this sprint's actual job.

**A real Streamlit rerun trap, caught before it shipped.** The natural
place for a "Subscribe" button is right after the results it subscribes
*to* — but that button lives inside the same `if st.button("Run audit"):`
block as the crawl itself. Clicking Subscribe triggers its own full
script rerun, and on that rerun the *Run audit* button reads `False`
(it wasn't what got clicked) — so the whole branch containing the
results and the Subscribe button never executes, and Subscribe is never
on the page to be clicked in the first place. Fixed by storing the
result in `st.session_state` and rendering results-plus-subscribe
outside the button's own `if`, keyed only on "is there a stored result"
— which survives the Subscribe click's rerun where a local variable
would not.

**Verified for real, not simulated — and the earlier "no internet"
finding turned out not to be universal.** S41 and S43 (D-104, D-105)
both found this sandbox has no outbound internet and verified their
logic without a live crawl. This time, a live authenticated run against
`creagent.be` actually completed — real crawl, real PDF, real score.
Subscribed through the actual UI, confirmed the row. Then ran
`monitor_audits.run_audit_monitoring()` directly against it: real crawl,
real PDF, a real Brevo send, `audits.file_path_pdf` correctly populated
on the new row — confirmed by comparing it directly against the same
domain's earlier row from the Streamlit flow, still `NULL` — and
`monitor_runs` written with `monitor_type='audit'`, `total_saved=1`,
`total_errors=0`. Unsubscribe confirmed live too. Every test row, the
uploaded PDF, and the disposable test account were deleted afterward;
`get_advisors(type="security")` re-run after the migration and clean.

---

### D-107 — S45 scope-locked: two disconnected surfaces, not one, and a gap
found in what "populates the action plan" actually requires

*22 September 2026. Design-only session — nothing built, no code shipped.*

The roadmap's one-line S45 note blended two competitors' models (Adequacy's
ungated public quiz feeding an in-product questionnaire; DPO Europe's
gated-email checklist emailing a PDF) without saying which parts applied, and
left the real architectural question open: `app.py` gates every page behind
`is_logged_in()` before `st.navigation` builds, so a public lead-gen quiz has
nowhere to live in the app as it stands today.

**Decided with the user, both against the user's own initial lean on one of
the two.** First question — how a public visitor reaches stage 1 — the user
leaned standalone, agreed: a small surface disconnected from the gated app
entirely, not a carve-out of `is_logged_in()`'s security boundary for a
marketing tool, and explicitly not a resurrection of D-104's dead anonymous
audit-flow finding (separate surface, separate decision, D-104 stays open).
Second question — whether stage 2 reuses the existing gap-assessment engine or
gets its own NIS2-only questionnaire — the user leaned standalone here too,
reasoning that the acquisition objective meant "not a real audit." Pushed back:
that framing argues *for* reusing `pages/gap.py`/`gap_assessment.py` at stage
2, not against it — stage 2 only happens after signup, which is exactly the
moment the product needs to prove itself with its real scoring engine rather
than a second, parallel NIS2 rubric that would drift from the real obligations
model over time. The user accepted the reversal.

**Rejected outright: DPO Europe's gated-PDF pattern.** An email wall on stage
1 contradicts the "ungated, no email wall" note already in this log and pulls
in infrastructure (email capture, PDF generation, S43-style domain
verification) a pure lead-gen quiz does not need.

**Found while checking the "populates the action plan" claim against the
actual codebase: it doesn't, yet.** `tasks.py`'s six producers
(`obligations_due` through `inventory_gaps`) never read `gap_assessments`
rows — a gap-assessment's findings live only in that table and `pages/gap.py`'s
own UI, never in the dashboard's action-item register. Stage 2 "populating the
action plan" therefore requires a seventh producer (`gap_findings`, reading the
client's latest assessment and emitting a `_finding()` per unmet obligation)
that does not exist today — not a new mechanism, but real, net-new work rather
than something already wired.

Full design in section 3b's S45 scope lock.

---

### D-108 — S45's infrastructure built and verified the same day it was
scope-locked, and a real precedence bug found while wiring it in

*22 September 2026.*

D-107 scoped S45; this session built the two pieces of infrastructure it
identified, the same day.

**Stage 1.** `quiz/quiz_app.py` — 10 fixed questions, one per NIS2 Art.
21(2)(a)-(j) measure category, a hardcoded 0-3 point rubric, result shown
inline, no persistence, no email wall, CTA to `APP_BASE_URL`. **Found while
first verifying it live: launching it from the repo root put every gated
page in its sidebar.** Streamlit's legacy multipage auto-discovery lists any
`pages/` directory sitting next to whichever script it runs — confirmed by
actually clicking through to `documents.py` from the quiz's own sidebar,
which executed the real page directly with no `is_logged_in()` check (it
only failed to render real data because `st.session_state` had no `user` key
to read, an accident, not a gate). Fixed by moving the file to `quiz/`, a
directory with no `pages/` sibling, which removes the discovery path
entirely rather than relying on nothing being clicked. Re-verified after the
move: clean sidebar-free render, all 10 questions answerable, scoring
confirmed correct (19/30 against a known set of answers), CTA present.

**Stage 2.** Traced `obligation_register.py`'s own docstring — *"why this is
not a fourth evaluator"* — and found it already defines a `gap_results`
parameter on `evaluate()`, built for exactly this (a gap assessment's
findings feeding the register at `SOURCE_ANALYSED` precedence, below a real
derivation or an in-force document, above a client's own declared answer).
`pages/obligations.py` never actually passed it. That is the real fix, not a
new `tasks.py` producer as D-107 first guessed — `obligations_due` already
reads `verdicts`, so once `gap_results` reaches `evaluate()`, the action plan
populates itself with no new producer at all. Added
`gap_assessment.load_latest_gap_results()` (drops `not_assessed` findings
before they reach the register — that status means no evidence, not a
verdict, and `evaluate()`'s vocabulary has no such status to place it in) and
one `gap_results=` argument at the actual call site.

**Verified for real, under real RLS, not simulated.** A disposable test
account and client, a `gap_assessments` row with a `missing` finding on
`nis2_01` (chosen for having no derivation and no in-force document, so
`SOURCE_ANALYSED` was the only candidate that could win), signed in for a
real access token rather than relying on `st.session_state` in a headless
script, confirmed the row was fetchable under the test user's own RLS,
confirmed `evaluate()` returned `status=missing, source=analysed`, and
confirmed `tasks.obligations_due()` produced the matching finding — the full
chain, not just the query. Separately smoke-tested the live Obligations page
with a second disposable account: renders correctly, 40 outstanding tasks,
no regression. Every test row and both accounts deleted afterward;
`get_advisors(type="security")` shows nothing new — no schema changed this
session.

**A red herring, recorded so it isn't repeated.** A direct URL navigation to
`/obligations` on a logged-out browser tab appeared, briefly, to execute the
page's code before crashing — looking exactly like the reachability hole
D-104 described. It wasn't: `app.py`'s hard gate at the top of the script
(`if not is_logged_in(): ... st.stop()`, before `st.navigation` ever builds)
is intact and unchanged. The hard `navigate()` call had dropped the
browser's WebSocket connection entirely, which is what actually clears
`st.session_state` — ordinary Streamlit behaviour, not a routing bypass.
Confirmed by logging in properly and clicking through the sidebar instead,
which worked exactly as it should.

**Still open, not part of this delivery.** `PROFILE_QUESTIONS` stays at 9;
growing it toward the 32-question calibration is real legal-content work,
not something to author unreviewed in a coding pass. `quiz/quiz_app.py` is
written to be deployed separately but isn't deployed anywhere yet — that is
an infrastructure/hosting step outside what this session can provision,
the same kind of gap S44's GitHub Actions secrets left for the user to
configure.

### D-109 — CCB advisories monitored title-only, and dropped when another source covers them

*27 September 2026.*

`ccb.belgium.be` article pages sit behind Akamai bot protection (403 to any
script). Its two RSS feeds load fine but carry no body: `news.xml` a one-line
teaser, `advisories.xml` a title only. **We do not work around the block** —
it is deliberate on CCB's side; asking them for access is logged in section 7.

`CCB (Advisories)` was added as a source anyway, because most of its warnings
are Belgian-only (in a 10-item sample: 7 unique, 2 already covered by CERT-EU,
1 repeated in CCB's own feed). It is flagged `skip_if_covered`
(`migration_ccb_advisories.sql`): `monitor.find_covering_update` drops an
item when another source's update in the last 45 days shares a CVE, or its
title shares the same product names within 14 days, or the same source
already has that exact title. Checked before the Mistral call, so dropped
items cost nothing; flagged sources run last so they also see what the
full-text sources saved in the same run.

**One-way on purpose.** The title-only copy is always the one dropped; a
full-text source (CERT-EU) is never skipped in favour of it, even if CCB
publishes first. *Rejected:* symmetric dedup keeping whichever came first,
which would regularly keep the copy with no content.

### D-110 — S42 closed: every audit flow links its stored report to its row

*30 September 2026.*

As D-105/D-106 found, "email delivery" as literally named had nothing left
to build (`send_audit_report()` already delivers); the real gap was
`update_audit_path()` never being called by the two existing flows in
`pages/audit.py`. Both now call it after a successful upload; the anonymous
flow also keeps `save_audit()`'s return value, which it previously dropped.
Verified against production with the page's own call sequence (row saved,
report uploaded, path linked, test row and file removed after).

**Backfill: one of three existing rows.** The 31 July logged-in audit matched
its stored report exactly (same user, same second) and was linked. The two
June rows have no report in storage.

**Found, not fixed: four stored reports with no row.** Three from 31 July on
the founder's account — rows lost to the S21-era save failures (D-06). One
from 22 Sept under a user id that no longer exists in `auth.users`: deleting
that account left its report behind in `audit-reports`. **That is S40's
problem in miniature** — user deletion has to remove Storage objects too, and
now that every flow links `file_path_pdf`, S40 can find them from the row.

### D-111 — S45 profile questions: 31, grouped by regulation, only the client's regulations scored

*30 September 2026.*

`PROFILE_QUESTIONS` 9 → 31: one question per operational obligation that had
none (11 GDPR, 8 NIS2, 3 AI Act), drafted in
`scope/s45_profile_questions_review.md` and approved by the user before
shipping, per D-108. Every operational obligation now has a question. Before,
those 22 were judged by Mistral reading the first 4,000 characters of all the
client's documents combined — mostly `missing` on weak evidence. Now the
client's answer decides, as the original 9 already did.

**Help notes** under questions that need clarifying, shown between question
and options rather than in a tooltip. The children question states the GDPR
Art. 8 age per country, verified 30 Sept: 13 BE, 15 FR (joint consent below
15), 16 NL (parental consent under 16 for any consent-based processing, UAVG
Art. 5), 16 LU; under-18s are minors under civil law in all four.

**Grouped by regulation, and only the selected ones asked** — asked for by the
user because clients subscribe to one, two or all regulations.
`profile_questions_for(regulations)` drives the gap page; a question shared by
two regulations (`training`) is asked once. **Consequence, deliberate:**
`run_gap_assessment` now marks obligations of unselected regulations
`not_assessed` instead of scoring them, otherwise every unasked question would
count as a gap. A GDPR-only client previously got a NIS2 and AI Act score from
answers it should never have been asked for; it no longer does. A client with
no regulations recorded is still asked and scored on everything.

### D-112 — S48 delivered: onboarding auto-detection, suggest-and-confirm throughout

*30 September – 1 October 2026. Scope lock in section 3b.*

Built as scoped, in four parts:

1. **`detection.py`** (pure module): homepage scan (script sources, embeds,
   inline code, headers, and the public Google Tag Manager container) plus
   DNS (MX, SPF), matched against `vendor_domain_patterns`. New fingerprint
   types `mx` and `spf_include` (`migration_s48_detection.sql`); 38
   fingerprints over 13 vendors, was 18 over 11. **The GTM container was
   worth reading:** on hubspot.com, LinkedIn Insight Tag and Meta Pixel were
   visible *only* there. A company's own domain never counts as its vendor.
2. **`company_registry.py`**: one record shape from FR (official API, free)
   and BE (CBEAPI, `CBEAPI_KEY`), provider chosen by `REGISTRY_BE_PROVIDER`
   so the move to the official BCE/KBO service is one adapter. BE numbers
   checked by modulo 97 before any call. Formats match existing client data
   (short legal form, two-line address); FR INSEE codes mapped to their
   abbreviation, left blank if unmapped rather than printed as a number.
   NACE division → RECOSA sector, a suggestion only.
3. **Systems page:** *Scan your website*, prefilled from `website_url`.
4. **One new-client form** (`client_setup.py`) replacing three copies
   (first-run welcome, Chat, Profile): optional company number + *Look up*
   prefills name, sector, website; *Create client* stores the registry
   fields and scans the website.

**Added in review with the user, beyond the scope lock:**
- *Other services found* get a one-click **Add** (`add_detected_service`):
  a bare system named after the host, category only where the evidence
  says it (mail host → email; script host left blank, not guessed), and a
  note that it came from the scan. A list the user had to retype was poor
  UX.
- **Every scan is kept** (`website_scans`, `migration_s48_website_scans.sql`):
  date, website, findings with evidence. Append-only for users (SELECT and
  INSERT policies only), since a scan records what was observed that day;
  rows go with the client or the account (CASCADE, as systems do). The last
  scan is shown on return, so its suggestions can be added without
  rescanning; a *Scan history* toggle lists all of them.

**Unchanged from the scope lock:** nothing reaches the inventory without the
user's click; NIS2 applicability is not derived from the NACE code.

**Verified:** live on the Systems page (scans of creagent.be, hubspot.com,
recosa.eu; the **Add** for one.com used by the user on creagent) and on the
Profile form (BE lookup of creagent's own number); headless, a throwaway FR
client created end to end, then deleted with its scan.

**Open:** `CBEAPI_KEY` in Streamlit Cloud Secrets and a redeploy (installs
`dnspython`). A scan takes ~20–25 s on a tag-heavy site. CBEAPI still shows
pre-2019 short forms (creagent: SPRL, now SRL); the field is editable
before saving.

### D-113 — Three session and client-picker bugs, found while testing S45 and S48

*30 September 2026. None in a sprint's scope; all fixed because they made
the app unusable to test, and S40's session hardening is where the
remaining work belongs.*

1. **Logout loop.** The Chat account menu's *Log out* link sets
   `?logout=1` and nothing removed it, so every later login landed on Chat
   and was logged out again within seconds. Now cleared before logging out.
   And `logout()` used supabase-py's default **global** sign-out, revoking
   every session of the account: logging out on one device silently logged
   the user out everywhere at their next click. Now `scope: local`.
2. **Random logouts.** `init_auth` exchanged the single-use refresh token on
   **every rerun**; overlapping or interrupted reruns presented a spent token
   (`refresh_token_already_used`, dozens of times that afternoon) and the
   failure cleared the session. Now refreshes only when under 5 minutes are
   left on the access token, and a failed refresh while it is still valid
   keeps the user logged in.
3. **Client picker.** `get_active_client` preselected the first client and
   stored it on the first run, then ignored the user's actual choice; and
   once a client was chosen the picker disappeared, leaving Chat's picker as
   the only way to switch. Now nothing is preselected, and with 2+ clients
   the picker stays on every page that uses it, showing the current client.
   Switching from a page starts a fresh chat, as Chat's own picker does.

**Still open, for S40** (logged in section 7): a browser refresh logs the
user out, because the session lives only in `st.session_state`.

### D-114 — Roadmap reset: S39/S40 replaced by S49/S50, S11 abandoned, open items closed first

*22 October 2026. By request, not by discovery.*

**Order of work from here:** finish S45 (public quiz deployment) and S48
(`CBEAPI_KEY` secret + redeploy), then S49, then S50. S47 was confirmed
complete against the code the same day: all ten client-facing pages that
read a client use `get_active_client`, and no `.single()` or `clients[0]`
lookups of the clients table remain (the one `clients[0]` left is
`active_client.py`'s own single-client branch).

**S39 cancelled → S49, *Migrate to production environment with EU
sovereignty*.** The new name states the goal (a production environment
under EU jurisdiction) rather than the move. D-67 and D-68 still hold:
before beta, self-hosted Supabase, app containerised on EU infrastructure.

**S40 cancelled → S50, same scope.** GDPR deletion + session hardening,
including the refresh-logs-out bug and the PDF/ODT fallback from
section 7. Still the only sprint that *is* the beta gate.

**S48 and S51 are different axes, both kept.** S48 (delivered) sets up
*one* company quickly: registry lookup and website scan. S51 — now S53 —
is *many* legal entities or divisions and many users under one
enterprise account. Nothing in S48 builds toward S53.

**S11 abandoned.** Never built (see section 2). Its premise — pre-fill
document generation from an uploaded file — is covered by the client
profile and S48's lookup and scan. The useful half is kept as **S66**:
read a client's existing privacy policy or RoPA to suggest inventory
entries, suggest-and-confirm as in S48.

*Rejected — keeping the S39/S40 numbers and only renaming S39.* Asked for
explicitly: the new sprints sit after the last delivered one, so the
numbers read in the order the work will happen.

### D-115 — The free checks become a funnel: optional email first, results after signup, a trial behind every other page

*22 October 2026. By request.*

Inserted as **S49**, ahead of the migration (now S50) and the beta gate
(now S51); scope lock in 3b.

**Adopted, from the user:** collect the email at step one, as an
incentive rather than a wall — giving it gets the full result by email,
and RECOSA gets the lead. The prospect can also skip it and sign up to see
the result in the app. A registered account sees its result and nothing
else: any other menu item leads to the subscribe page with a free trial.

**Revises D-107's "no email wall".** The quiz stays usable without an
email; what changes is that the breakdown is the reward for an email or an
account. D-107's reason still holds — no gate before the score.

**Answers travel in the link, the email does not.** Ten digits carry no
personal data; an email address in a URL ends up in logs and referrers.

*Rejected — gating the whole result behind the email.* Fewer completions,
and the score alone is what makes someone want the breakdown.
*Rejected — free access with no trial.* Signing up today unlocks
everything, so there is nothing to convert to.

**Extended the same day to the GDPR website check**, by request: free
summary, full PDF report by email (still only to the site's own domain,
S43), full findings after signup. It moves to the public surface and
replaces the unreachable anonymous branch of `pages/audit.py` (D-104).

### D-116 — S49 built: the free checks funnel, and two older holes it exposed

*22 October 2026, same day as the scope lock. Verified locally against the
production database with a throwaway account, deleted afterwards.*

**Built as scoped (3b):**
- `migration_s49_funnel.sql` — `leads`, `funnel_events` (RLS on, no
  policies), three `SECURITY DEFINER` functions the public app calls with
  the anon key: `submit_lead` (validation, S43 domain match, one report per
  site, one per email per 24 h, five per IP per 24 h, 24-month purge),
  `start_website_check` (3 per IP per 24 h; IPs cleared after 7 days),
  `record_funnel_event`; view `funnel_daily`. `profiles` gains
  `subscription_status` (`registered` / `trial` / `active` / `expired`),
  `trial_ends_at`, `signup_source`, `pending_result`. The one existing
  account was set `active`. Tested as `anon`: every refusal path, and no
  read access to either table.
- `funnel.py` (pure) and `funnel_ui.py` — quiz content, scoring,
  weakest-first breakdown with advice, the declared-answer mapping, the
  signup link. `audit_view.py` — the website result renderer, `locked`
  for the free summary.
- `quiz/quiz_app.py` — NIS2 quiz and GDPR website check as two tabs
  (`?tool=website` opens the second). Score free, breakdown/findings
  locked; optional email sends the full result (`send_quiz_result`, or the
  PDF report with a signup link); CTA carries `?src=` + `?quiz=` or
  `?site=`, never the email.
- Client app: the link is parked in session state and cleared from the
  URL; the login screen opens on *Sign up*; the signup form no longer asks
  for a plan; the result rides on the profile, so it survives email
  confirmation. A `registered` or `expired` account gets *Your free check*
  (`app_pages/free_check.py`) plus the full menu, every item of which opens
  the subscribe page (`subscribe_view.py`). Quiz answers are written to the
  register as declared answers, once, never over an existing response.
  Trial: 14 days of Professional, once; expiry is checked on each load. A
  plan request is a billing ticket; the admin sets *Subscribed* on the
  Users page, which now also shows status, trial end and signup source.

**Found and fixed on the way:**
1. **`pages/` ran pages without `app.py`.** With the folder named `pages/`,
   Streamlit's legacy auto-discovery executed a page file directly in any
   run that had not yet called `st.navigation` — a fresh load of
   `/dashboard`, or a click in the page list the sidebar showed during login
   and onboarding. That skipped the login check (only a crash on the
   missing session stopped it) and would have skipped the subscribe gate.
   Renamed to **`app_pages/`**; `/dashboard` while logged out now shows the
   login screen. The same mechanism D-108 found from the quiz's side.
2. **Clients could never open a support ticket.** `create_ticket` read the
   new thread back after inserting it, but a client may only read a thread
   once its ticket exists — 42501 for every non-admin. The one admin
   account passes `is_admin_user()`, so nobody saw it. The thread id is now
   generated client-side and not read back. This fixes the Help widget too.
3. **The crawler took ~70 s and fetched whatever it was given.** It is now
   public, so it refuses non-public addresses on every redirect hop
   (loopback, metadata, private ranges, unresolvable), and fetches the
   candidate pages in parallel — recosa.eu: ~70 s → ~7 s, same pages found.

**Removed:** the anonymous branch of the Web Audit page (unreachable since
D-104) — the free check now lives in the public app. `check_site_domain_used`
and `check_ip_rate_limited` in `database.py` are left unused.

**Open:** the public app's secrets on Streamlit Cloud (`SUPABASE_URL`,
`SUPABASE_KEY` — the anon key, `BREVO_API_KEY`, `BREVO_FROM_EMAIL`,
`BREVO_FROM_NAME`; `APP_BASE_URL` is already set), then one live
run-through including a real result email. Until then the live quiz's
email step answers "couldn't record your request". The quiz copy still
needs its review. Supabase's advisor lists the three new functions as
callable by `anon` — intended.

**Live, same day.** Secrets set; client app rebooted (the first push left
it with an `ImportError`: Streamlit Cloud loaded the new `app.py` against
the old `database.py` still in memory — a reboot cleared it). Verified on
production: a website check of creagent.be from the public app (counted,
IP recorded), the quiz link opening *Sign up* with the parameters cleared,
`/dashboard` logged out showing the login screen, and a quiz result email
requested, delivered and opened (Brevo log, 16:42). **Brevo had IP
blocking on**: every send from an address not on its list was refused,
which Streamlit Cloud cannot satisfy (no fixed IP). Turned off by the user;
this likely also affected the client app's audit reports, ticket
notifications and invites until then. Refusals are now logged with Brevo's
reason. Test leads were deleted.

### D-117 — S53 built: incidents, clocks, drafts and reminders

*22 October 2026, same day as the scope lock. Taken ahead of S50 and the
S51 beta gate, by request.*

**Built as scoped (3b):**
- `migration_s53_incidents.sql` — `incidents` (updatable, no DELETE
  policy) and `incident_events` (append-only: no UPDATE or DELETE), access
  through `has_client_access` so workspace members can log too. The
  verified reporting channels merged into the BE and FR jurisdiction
  metadata. Tested as a user: update allowed, timeline edits and deletes
  affect zero rows.
- `incident_rules.py` (pure) — regimes, clocks, reminder stages, the
  processor chain (systems → processor activities → counterparties), the
  action-plan producer, and the drafts in EN and FR: GDPR Art. 33(3),
  Art. 34(2), Art. 33(2) per controller, and the three NIS2 reports with
  CCB's listed contents. `[to complete]` where RECOSA does not know.
- `app_pages/incidents.py` — *Incidents* under Compliance: log (clock
  starts), first hour, assess (with reasons, and the systems can be
  corrected here), notify (authority, portal, draft, record as sent with
  reference), close with review, timeline. Times in Brussels time,
  labelled.
- Dashboard banner and action-plan tasks for every open deadline;
  `monitor_incidents.py` + `.github/workflows/incident_reminders.yml`,
  hourly, one email per deadline and stage ('soon' under 6 h, 'overdue'),
  recorded as a `reminder` event so it is never repeated.

**Decided while building:**
- **NIS2 scope falls back to the client's regulations.** `nis2_in_scope`
  was unset on every client; treating unset as "out of scope" would have
  hidden the 24-hour clock. The page says so and points to the Profile.
- **The final report has no date until the notification is recorded** —
  CCB counts it from the notification, not from discovery.
- **72 hours are 72 real hours**: across the 25 October clock change the
  local due time moves by an hour, which is correct.
- The task list's *Due* column now shows text dates; mixing dates and
  empty strings made Arrow fall back with a warning (pre-existing, first
  triggered by incident tasks).

**Verified:** rules unit-checked (states, DST, month-end, processor chain);
the page in AppTest end to end (assess, controller draft, record with
reference, close); on the production database with a throwaway account —
logging an incident, the clocks, the Dashboard banner, RLS; the reminder
job run twice with sending stubbed (one reminder, then none). The account
and its data were deleted.

**Open:** the CNIL's notification channel (site in maintenance on
22 Oct); the draft texts and the procedure, for counsel; a real reminder
email, which needs a real incident or a test with a real inbox.

### D-118 — S53 part 2: the incident team, the documented flow, the legal gaps

*23 October 2026.* Prompted by the user asking whether part 1 met the legal
requirements and what happens after sending. Checked against GDPR Art.
33/34 and NIS2 Art. 23 — from the texts as known, not a fresh reading of
the Official Journal, and not counsel. Scope in 3b, part 2.

**Built:**
- `migration_s53_part2.sql` — `incident_contacts` (no DELETE: deactivated,
  so past alerts still name them); on `incidents`: `gdpr_risk`
  (none / risk / high), `subjects_exemption` (Art. 34(3) a/b/c),
  `subject_categories`, `affects_recipients`, `intermediate_due`; event
  types `alert`, `followup`, `request`; `clients.breach_notice_hours`.
- `incident_rules.py` rewritten: the risk test decides the GDPR
  notification; Art. 33(2) applies to every breach, with contractual hours
  when recorded; NIS2 recipients, intermediate, progress and final reports
  with Art. 23(4)(e)'s "one month after handling ends"; a clock per team
  member with a contractual deadline; `alert_targets`; drafts gained the
  reasons for delay, supplementary information, the public communication,
  the recipients notice, the intermediate and progress reports.
- `app_pages/incidents.py` — tabs *Incidents* / *Incident team*; per
  incident: 1 Team (who was alerted, alert the rest), 2 First hour (lead's
  phone), 3 Assess (risk test; a "no risk" decision needs its reason),
  4 Notify (the edited text is stored as sent; a late GDPR notification
  can't be recorded without its reasons), 5 Follow up (supplementary
  information, the CSIRT's request, authority notes), 6 Close, Record &
  file (PDF).
- `incident_file.py` — the incident file: facts, assessment, decisions and
  reasons, deadlines, every text sent with its reference, alerts, timeline,
  review.
- Team alerts by email (`send_incident_alert`), content-light, on logging
  and when the assessment newly makes it personal data or significant;
  recorded with recipients. The reminder job includes team contract
  deadlines.
- **Procedure document version 2** (`template_seed_breach.py`,
  `seed_s53_breach_v2.sql`, applied): the team table (block
  `incident_team`), the risk test and exemptions, the processor's notice
  with contractual hours, NIS2 recipients, late reasons, intermediate and
  progress reports, who sends what, the incident file. The reporting
  timeline table updated to match. Version 1 superseded; clients with a v1
  procedure in force get S36's "update available" task.

**Verified:** rules unit-checked (risk levels, exemptions, processor
contract hours, progress/final dates, intermediate, contact clocks, alert
targets, drafts in EN/FR); the page flow in AppTest (manual alert, a
no-risk decision without reason refused, high risk alerting the DPO, a late
GDPR notification refused until its reasons are filled in then stored with
them, a follow-up, the PDF); the incident file's content; v2 rendered
locally in EN/FR with and without a team, then stored byte-identical; RLS
on the live database with a throwaway account (deleted).

**Live run-through, 23 Oct**, on the user's account with their login,
on the test company Inventory Analytics: team member added, a TEST
incident logged — **the alert email was received** — assessed, the GDPR
notification recorded as sent (text stored, clock stopped), the incident
file built, the procedure generated from template v2 with the team table.
All test data deleted afterwards and the company restored.

**Still open:** the CNIL channel; counsel's review of the procedure v2,
the decision questions and the drafts; a real reminder email; whether
sector regimes (DORA, telecom, trust services) stay out.

**"Who does what" answered by the team (23 Oct).** Still required for the
procedure, but with no written text it is filled from the team: the
incident lead and deputy with their phone or email. Written text wins; a
team with no lead or deputy still blocks, and says so.

### D-119 — S49 part 2: one form, the result after confirmation, own site only, one email layout

*26 October 2026. From the user's review of the live public app.* Scope in
3b, S49 part 2.

**Revises D-115's "email OR account".** One form creates the free account;
the full result is emailed once the address is confirmed and shown in the
app at first login. *Why:* two calls to action on one page, and an emailed
report anyone could have sent to a colleague's address — the domain match
proved the domain, not the person. Confirmation proves the person.

**Built — with no database change** (the Supabase connector was down):
- `quiz/quiz_app.py` — the email-only forms and the separate signup button
  are gone; one form per check ("Complete the form below and you'll get
  access to the full report, including a PDF version sent to you"): email,
  password, marketing consent, privacy link. Supabase sign-up with the anon
  key; the free check, source and consent ride on the account as user
  metadata. The website tab says, up front, that the free check is for your
  own site, how the email domain proves it, how a brand site on another
  domain can be proven, and that paid plans check any site. The public app
  no longer sends email and no longer needs the Brevo secrets.
- `funnel_delivery.py` — validates the metadata (visitor-controlled), the
  own-site rule (same domain, or proven), site proof by meta tag on the
  homepage or DNS TXT record (`recosa-site-verification`), and `deliver()`:
  sends the quiz result or the website report with a fresh PDF, once, flags
  the account, records the lead with the consent given at signup.
- Client app — first login copies the metadata to the profile; the free
  check page locks a website report until the site is proven (token, the
  two ways to place it, Verify), then unlocks it and sends the copy.
- `monitor_funnel.py` + `.github/workflows/funnel_delivery.yml`, every 15
  minutes — sends to confirmed accounts that have not logged in yet; an
  unproven site waits.
- `email_sender.email_layout()` — one shell for every email in the brand
  colours (dark blue #003366, teal rule; red rule for incident alerts and
  missed deadlines). The S6 navy/purple is gone from the report and quiz
  emails; regulatory alerts and incident emails moved onto it too.

**Verified:** the rules and the meta-tag proof (fetch stubbed); the public
form in AppTest with sign-up stubbed (payload, redirect, consent, the
confirmation message, the old forms gone); the free check page's proof
flow in AppTest (locked, token shown, verified, unlocked); the scheduled
sender on the live database with three throwaway accounts — confirmed quiz
sent once and flagged with its lead, unproven site held, unconfirmed held,
second run silent; accounts deleted. Every email rendered offline.

**Live test, 26 Oct**, with the user's own address (their account moved to
a temporary address for the test, then restored): sign-up, confirmation
email (new template, Brevo SMTP), first login, full report shown. Found and
fixed on the way: Supabase's SMTP login was wrong (535); Brevo's IP
blocking had been switched back on; a stale module crashed first login
(getattr now); a new account with no company was stopped at "set up your
first client" before its report (free check now first); the in-page send
was killed by any rerun with no trace (now a background thread, logging
its result — pushed, not yet seen live); existing addresses get a "log in
instead" line. Test accounts and records deleted. **S49 closed by the user
on 26 Oct.**

**For the user:** check Supabase Auth's email settings — the confirmation
email now carries the funnel, so its sender should be the custom SMTP
(Brevo) rather than Supabase's rate-limited default, and the app's address
must be an allowed redirect URL. The `leads` table now records confirmed
sign-ups only; `submit_lead` is unused.

---

### D-120 — Usability audit, batch 1 (quick wins), 26 Oct

The intermediate usability audit (26 Oct, 35 issues) grouped twelve small
fixes into batch 1: C1, C2, C4, C5, H6, H7, M1, M3, M5, M6, M12, L1.

- **Menu (C1, C2, M12):** group titles visible again (the CSS targeted a
  testid Streamlit no longer emits); "View more" and Log out readable;
  primary buttons dark blue on teal instead of white on teal.
- **Phone (C4):** the sidebar starts collapsed on narrow screens
  (`initial_sidebar_state="auto"`).
- **Incidents (C5):** the NIS2 scope pointer names the Obligations page and
  links to it (a button + `switch_page`; `st.page_link` fails when the
  target page is not registered).
- **Words, not codes (H6, L1):** new `display.py` holds the on-screen names
  for regulations, countries, company size, dates and plurals. No sprint
  numbers, no `EU_AI_ACT`, no "FTE", no "former name"; countries are
  written out (flags show as bare letters on Windows).
- **Language note once (H7):** `register.status_note(...,
  include_unavailable=False)` drops "not available in NL — on us" from each
  row; `register.unavailable_banner()` says it once per page (Dashboard,
  Compliance Record).
- **Titles = menu labels (M1), one date format "22 Oct 2026" with Brussels
  time where it matters (M3), proper plurals (M5).**
- **M6 is data, not code:** creagent has two activities named "Internal
  collaboration and messaging" (10 Aug, 16 min apart, purposes "Team
  communication via Teams" / "Team communication and coordination"). Left
  for the owner to merge or rename.

---

### D-121 — Usability audit, batch 2 (navigation), 26 Oct

Issues C3, H1, H2, H3, H4, H9, H11, M9.

- **The menu is drawn by app.py** (`st.navigation(position="hidden")` +
  `st.page_link`), because st.navigation always renders above anything the
  app puts in the sidebar and the company switcher belongs on top. Groups:
  Home, Action plan · Assess (Obligations, Gap Assessment, Risk
  assessments) · Records (Systems, Documents) · Respond (Incidents) · Tools
  (Web Audit, Assistant) · Account (Company profile, Account, Team, Alerts,
  Activity Log, Support, Log out). Compliance Record and Incident wording
  are `visibility="hidden"` pages, reached from Documents and from a tab on
  Incidents.
- **One company switcher (H1)** at the top of the menu, multi-company
  accounts only (`active_client.render_company_switcher`). The per-page
  "Select client" box and Chat's two pickers are gone. With nothing chosen,
  the first company is used — reversing the 30 Sept rule, because the choice
  is now visible on every page and each page names its company.
- **Home (H2)** is the old Dashboard, default page, with a "What to do next"
  box: the three most urgent tasks (incident deadlines excluded, they have
  their own box), links to the action plan, unread alerts and support
  replies. Filled at the end of the script so the status does not wait.
- **Action plan (H3)**: the task list moved off Obligations to its own page.
  The register and tasks are computed in `obligation_view.load_state`,
  shared by Obligations, Action plan and Home.
- **Company profile (H9)**: one page to edit a company — identity,
  regulations, document languages (not editable anywhere before), website,
  contacts; NIS2 scope stays on Obligations, linked. `database.update_client_fields`
  writes only `CLIENT_PROFILE_FIELDS`.
- **Profile split (M9)**: Account (name, interface language, password,
  plan) and Team (invitations).
- **Assistant (H11)**: country, language and depth under "Advanced
  settings", explained; country defaults to the company's.
- **Not as proposed:** gap and risk stay two pages, not tabs (each page can
  `st.stop()`, which would stop the other tab too); the account items are a
  menu group, not an avatar menu (Streamlit has no slot for one).
- **Speed:** `database.get_supabase()` built a new client — a new HTTPS
  connection — on every call. It now reuses one per session and token, and
  `get_supabase_admin()` one per process. Measured locally: Home 35 s → 6 s,
  Action plan ~17 s → ~3 s.

---

### D-122 — Usability audit, batch 3 (guidance), 27 Oct

Issues H10, M7, M8 and missing items 1–3 (getting-started checklist, user
tips, glossary).

- **Page tips** (`guide.py`): a "What is this page for?" panel on 13 pages,
  closed for good with Got it — stored in `profiles.dismissed_tips`
  (`migration_audit_tips.sql`, applied 27 Oct). Account has "Show page tips
  again".
- **Glossary** page (Account group): 18 terms in plain language with the
  legal reference, searchable. Content in `guide.GLOSSARY`.
- **Getting started** on Home: company profile → systems and activities →
  gap assessment → documents → adopted, each worked out from the data, with
  Start on the next step. Hidden once all five are done.
- **Incidents (H10):** deadlines whose regime is not decided are one line —
  assess in step 3, the earliest of them is due in N h — with the list
  folded. Home's incident box says the same, one line per incident.
  `incident_rules.findings` now carries `deadline_state`, `due_at` and the
  labels for that.
- **Obligations (M8):** one list across all regulations, what needs
  attention first, regulation and legal reference as columns; one selector
  opens the detail, plain description first. The NIS2 scope box explains
  essential and important in plain words (large companies in Annex I
  sectors are essential; medium ones there, and Annex II, important).
- **Systems (M7):** a read-only overview and a form per system; recovery
  objectives as a number plus minutes/hours/days, shown as "4 hours".
  Saving still goes through `commit_systems` (checked: an untouched save
  writes nothing; fields the form does not show keep their value).

### D-123 — Usability audit, batch 4: one headline figure, and flows, 27 Oct

Issues C6, H5, H8, M10, M11.

- **One answer to "how compliant am I?" (C6).** Decided 27 Oct: the headline
  is **% in place per regulation** — `obligation_register.score()`, the gap
  assessment's own formula (partly = half) applied to the live verdicts.
  Not applicable leaves the denominator; unknown counts as not in place;
  obligations not yet in force are not counted. Self-declared verdicts count
  fully and are shown as a count next to the figure. Rendered by
  `obligation_view.render_headline` on Home, Obligations and the Compliance
  record, identically. The others stay as named details: "Documents in force
  N of M" (the old 73% coverage), "Document quality, assessed <date>" (the
  gap score, with a rerun hint after 30 days). Home's On track / In progress
  words are gone; a one-time note (`guide.notice`) explains the lower figure.
  Obligations' counts now cover in-force obligations only, so they add up to
  the headline. For creagent: GDPR 68%, NIS2 40%, EU AI Act 6%.
- **Documents (H5):** two views — Your documents (default) and Generate a
  document. For your own company the company details are folded under
  "from your company profile", open only when a required field is missing.
  "An external company" is offered on Advisory only.
- **Alerts (H8):** mark all as read at the top, in one update
  (`database.mark_all_alerts_read`); filters by regulation and importance;
  "in French" label from `regulatory_updates.language`; read alerts folded.
- **Account plan panel (M10):** what the plan includes, trial days left,
  how to change.
- **Gap assessment (M11):** time per mode; progress bar per questionnaire;
  no option preselected (the first option, usually "Yes", used to score as
  compliant unasked); answers prefilled from the last assessment and kept
  across pages in the session. Not kept across logout — that needs a column.

- **Home's operational obligations** (the gap assessment's own counts for
  practices) are folded under "Your practices — what the gap assessment of
  <date> found", one line of counts instead of five metrics, so they read as
  a dated snapshot rather than a second score.

### D-124 — Usability audit leftovers, unused files, test data, 27 Oct

- **Audit leftovers:** Help uses Support's 🛟 (💬 is the Assistant's only);
  Support has a page title and says when we answer, message times readable;
  "Include drafts" says what it changes; Home's chat box says Assistant.
  Already done earlier: M4 (short metric labels, batch 4), M14 (Help is in
  the menu), L2 (readable company line in the Assistant, batch 1).
- **Alerts name the company** when an account has several: RA-2026-0050 was
  not a duplicate but one alert per company (creagent, Vantora Cloud).
- **Unused files parked in `_unused/`**, not deleted: the two old monitoring
  pages, three other unrouted admin pages, one-off scripts and the stale
  sprint-log copies. `_unused/README.md` lists each and why. Tracked
  `__pycache__` files removed from git (already in .gitignore).
- **Test data:** test incidents "Hacked" (creagent) and "Crap Hacked"
  (Inventory Analytics) of 26 Oct deleted; test support request
  "ddvdvdvdsv" closed. The duplicate "Internal collaboration and messaging"
  activity is left for the owner: the two rows differ (purpose, retention,
  systems), so which one is right is a content decision.

### D-125 — S50 prepared: Scaleway, one instance in Paris, 27 Oct

**Provider: Scaleway** (decided by the user 27 Oct), over Hetzner, OVHcloud
and Clever Cloud — French, Paris region, and Object Storage for backups in
the same place. Everything account-free is ready in `deploy/`; the runbook
is `docs/S50_RUNBOOK.md` (Part A is the user's: account, instance, security
group, bucket, DNS, Brevo SMTP key, deploy key).

- **One image** (`deploy/Dockerfile`, Python 3.12, LibreOffice Writer
  headless, Liberation fonts for Arial) runs the client app, admin, free
  check and the jobs. Secrets stay environment variables, as on Streamlit
  Cloud: no application code changed.
- **Two compose projects:** the official self-hosted Supabase at a pinned
  commit (fetched by `bootstrap.sh`), and `deploy/docker-compose.yml` with
  the three apps, Qdrant and Caddy (TLS). Only Caddy is public; it routes
  `api.` to Kong for `/auth`, `/rest` and `/storage` only, so Studio is
  reached over an SSH tunnel. `supabase.override.yml` binds everything else
  to 127.0.0.1 (Docker bypasses ufw; the Scaleway security group is the
  perimeter). The apps use the public API URL because signed download URLs
  go to the browser.
- **Jobs** move from GitHub Actions to the host crontab, installed disabled
  until cutover so the two never both send emails.
- **Backups**, new: nightly pg_dump, storage archive and Qdrant snapshot to
  a Paris bucket, expired by a bucket lifecycle rule, not by the script.
- **Migration scripts**, each ending in a count comparison:
  `migrate/migrate_db.sh` (Supabase CLI dump of roles, schema, data),
  `copy_storage.py` (files; the rows come with the database),
  `copy_qdrant.py` (collection settings, indexes, points). The Qdrant copy
  was run 27 Oct against the live collection into a local in-memory Qdrant:
  4,890 of 4,890 points. The storage listing was checked against Supabase:
  141 + 7 files, as in the database.
- `supabase_env.py` generates the Supabase secrets and signs the anon and
  service keys (signatures checked offline); it refuses to overwrite an
  existing `.env`.

- **Added the same day:** the recosa.eu site's Compliance Pulse feed is a
  Supabase Edge Function (`compliance-pulse`, S19/S20) whose source was in
  no repository. Copied from deployed version 4 into
  `supabase/functions/compliance-pulse/index.ts`; the self-hosted stack
  serves it, Caddy routes it, and the cutover changes the Framer AnySync
  URL. `cookie_consents` (S19) is empty, so nothing writes to it today.

**Not tested:** nothing has been built or started — no Docker on the
development machine. The runbook's Part B is written as a sequence of checks
for that reason, and step B5 verifies the port bindings, which depend on
Supabase's service names at the pinned commit.


### D-126 — Sign-up from the website, with a plan, 27 Oct

The waitlist on recosa.eu was deliberate for the MVP; the site will link
straight to sign-up, so that path now works end to end. Decided with the
user: **the website's plans** (Starter, Professional; Enterprise is
"contact us"), and **the trial starts at sign-up**.

- **Links:** `<app>/?signup=starter` or `?signup=professional` opens the
  Sign up tab with that plan chosen; `?signup=1` opens it on Professional.
  Add `&src=<page>` to count where sign-ups come from (default "website").
  Unknown plan values are ignored.
- **Sign-up form:** plan choice with price and one line each (from the
  pricing page — `auth.PLAN_INFO`, keep in step), "14-day free trial, no
  card", Enterprise contact link. The button reads "Start my 14-day free
  trial". A free check sign-up is unchanged: free account, result first.
- **After the button:** the form is replaced by "Check your inbox" with the
  address, the trial line, "Send the email again" (Supabase resend) and
  "Use another address". An address that already has an account gets the
  same screen and nothing is written (Supabase hides which addresses exist).
- **Trial:** `start_trial(user, tier)` at sign-up, on the chosen plan. The
  free-check path's trial button keeps the profile's tier.
- **Plans:** `starter` and `enterprise` added to `SUBSCRIPTION_TIERS` and the
  profiles check constraint (`migration_signup_plans.sql`, applied 27 Oct).
  Advisory stays, by request. The unlock page offers Starter and
  Professional trials, Enterprise contact and the Advisory request. Account
  → Plan: Starter can upgrade to Professional itself; Enterprise is by
  contact. Plan limits (credits, users, audits) are still S46.
- **First run:** "Tell us about your company" instead of "Set up your first
  client" (Advisory keeps the client wording); the button is "Create
  company".

Tested locally 27 Oct: links, plan preselection and switching, the empty
fields warning; the inbox screen and the unlock page rendered in AppTest.
Not tested: a real sign-up (it would create an account in production), the
confirmation email's landing page.

### D-127 — Login page redesigned after recosa.eu; forgot password, 27 Oct

The login/sign-up page looked like a bare Streamlit form ("the design is
horrible"). It is RECOSA's own page, not Supabase's — Supabase only stores
accounts, checks passwords and sends the emails — so it was redesigned in the
app, after a mockup the user approved.

- **`login_page.py`:** recosa.eu's look — Public Sans, navy #003366, slate
  #31506D text, turquoise #14C7D5 for small labels only, #E8EDF2 panels,
  white card with soft corners. Top bar with the R mark and "Back to
  recosa.eu"; a short pitch and the form card side by side, the form first
  on a phone. Styles are scoped to this page and loaded with `st.html`
  (`st.markdown` printed the stylesheet as text: a blank line ends its HTML
  block).
- **`auth.login_ui`:** a Log in / Sign up switch (segmented control) instead
  of tabs; the plans as two clickable cards (the chosen one's container key
  ends in `_on`, which the CSS reads); "Work email" and one password field
  (the eye icon replaces "Confirm password"); the button says "Start my free
  trial — <plan>"; a consent line linking the site's Terms and Privacy
  Policy. Login errors in plain words.
- **Forgot your password?** — pulled ahead from S51. The request answers the
  same whether or not the address has an account. The email's link must come
  back as `<app>/?token_hash={{ .TokenHash }}&type=recovery`: Streamlit cannot
  read the `#access_token` fragment of Supabase's default link. app.py
  verifies the token (`verify_otp`, type recovery), and the person chooses a
  new password before anything else. **Supabase "Reset password" email
  template changed on 4 Nov, reset tested and working** (dashboard →
  Authentication → Emails; the default link had landed on the login page); on the
  self-hosted stack after S50, the same template through GoTrue's
  `MAILER_TEMPLATES_RECOVERY` — set up in `deploy/` (email-templates/recovery.html).

Tested locally 27 Oct at 1280 px and 375 px: the layout, plan cards, the
switch, the forgot-password view and back. Not tested: a real reset email
(needs the template change), wrong-password message, a real sign-up.

### D-128 — S54 delivered: groups, three roles, and an audit trail nobody can edit, 28 Oct

Built the day it was scoped, by request, ahead of S50/S51. Migration
`migration_s54_groups_roles.sql` (applied as `s54_groups_roles` and
`s54_update_refuses_loudly`).

- **Roles in the database.** `client_role(client)` returns the caller's
  strongest role through ownership (always admin), a company membership
  (`workspace_members.role`, existing members became contributors — what
  they could already do) or a group membership. `has_client_access` (read)
  keeps its signature, so every SELECT policy is unchanged; every INSERT and
  DELETE policy on compliance data now uses `can_edit_client` (admin or
  contributor), and every UPDATE policy reads with `has_client_access` and
  checks with `can_edit_client`. That split matters: with edit access in
  USING, a read-only user's update matched no row, succeeded, and the page
  said "Saved". Now it fails with 42501 and the page shows the error.
  **Left on read access on purpose:** chat, answer feedback, alerts read,
  support tickets — a read-only user may still ask the Assistant.
  `task_events`: anyone with access writes `opened`/`closed` (the register
  reconciles on every read, D-78), decisions need edit. Team management
  (`workspace_members` insert/update/delete) needs admin; anyone with access
  sees who else has it; anyone can leave. Deleting a company stays the
  owner's alone.
- **Groups.** `client_groups` (one per Enterprise owner) and `group_members`
  (role per person, invite/claim like S38). A group is the owner's account:
  every company the owner owns is in it, including later ones — no
  `group_id` on `clients`, so nothing can drift. Enterprise owns unlimited
  companies (`tier_gates`). Invites by email, claimed at login with company
  invites (`claim_pending_invites`).
- **Audit trail.** Readable by everyone with access to the company (group
  members: every company of the group). Append-only for everyone, the
  service role included: a trigger refuses UPDATE and DELETE. **S51 must
  change that trigger deliberately** when it decides how a deleted
  company's trail ends (the FK from `audit_log` already blocked deleting a
  company with a trail). Newly recorded, with who did it: sign-ins (once per
  browser session, on every company the account reaches), team changes
  (invite, role change, removal, leaving; group ones on every company of
  the group), company profile edits (with the fields), company created,
  inventory (systems grid, activities, controllers, catalogue seeding, scan
  additions), task dismissals (with the reason), plan and subscription
  changes. Activity Log gained a **By** column (also in the CSV) and labels
  for the new events.
- **Pages.** Team: your role per company, role per person, invite with a
  role; non-admins see the list and can leave. New **Group** page (Account
  menu, shown to Enterprise accounts and group members): create/rename the
  group, the companies side by side with the headline figure per regulation
  and open tasks, open one, people across the group. Read-only users get one
  notice at the top of every page (`active_client._read_only_notice`).

Tested 28 Oct: RLS by impersonation in rolled-back transactions — a
contributor edits and dismisses but cannot invite; a read-only member
reads clients and the trail, writes `opened` task events, is refused
dismissals and audit inserts; a group read-only member sees all five
companies and cannot edit or invite; a group contributor edits; the owner
changes roles; UPDATE on `audit_log` refused even as table owner. App
logic and the Team, Group and Activity pages in AppTest with stand-in data
(role merging, refusals, read-only notice, By column) — no test wrote to the
live trail, which can no longer be cleaned. **Not tested:** a real second
account signing in, the invite email, the group overview against real
companies (slow with many: it computes each company's register).

**Read-only rough edges, fixed the same day:**

- *Refused deletes now fail loudly.* A DELETE policy with edit access in
  USING matched no row, and the page said it worked. USING now grants read
  access and a trigger (`enforce_client_edit_on_delete`, on all 11 tables
  with such a policy) refuses the row with 42501 and a plain sentence. Only
  the API's `authenticated` role is checked: the service role and cascades
  are not affected. Tested by impersonation: read-only delete and update
  refused (42501), contributor delete goes through.
- *Plain sentence instead of the database error.* `database.py` gives
  postgrest's `APIError` a `__str__` that turns any 42501 into "you have
  read-only access to this company, so changes are not saved…", so every
  page's existing `f"Could not save: {e}"` reads correctly without touching
  each page. Other errors print exactly as before.
- *Heavy actions stop before the work.* `active_client.require_edit(action)`
  warns and returns False for read-only users, used before document
  generation (AI call and conversions), the gap review and full check, both
  gap upload paths (which upload with the service role), and "Draft it for
  me" on Incident wording. Correction to the first draft of this entry:
  document generation never uploaded before being refused — the documents
  insert is refused first — but the generation work itself ran.
- In passing: `app_pages/gap.py` named an undefined `chosen` in the message
  after a reviewed document was saved — a NameError on every successful
  review upload. Now names the active company.

Buttons are still not hidden for read-only users: the notice at the top of
each page says why changes will not save, and the actions above say so
when clicked.
### D-129 — The free check starts with "which rules apply", carries both checks, and takes deep links, 28 Oct

The public app (recosa-checklist.streamlit.app) had two tabs, NIS2 Quick
Check and GDPR website check, each ending in its own sign-up form: the
account carried exactly one result (`pending["tool"]`), so whoever signed up
after one check never took the other, and an out-of-scope company was asked
ten NIS2 questions. Both checks stay — they test different rules with
different inputs — but the visitor is now sent to the ones that apply.

- **Flow** (`quiz/quiz_app.py`): 1. *Which rules apply* — company size,
  sector (NIS2 Annexes I/II grouped as a visitor names their business, plus
  "None" and "Not sure"), website yes/no, AI tools yes/no/not sure.
  `funnel.applicable_rules()` gives GDPR (always), ePrivacy (website),
  NIS2 likely / possible / unlikely (sector × size, the size-independent
  services as likely; essential vs important named), EU AI Act. A first
  indication, said on the page. 2. *The checks* that fit
  (`funnel.checks_for`): website first, then NIS2; each skippable. 3. *One
  result page and one form.* The checks not taken are offered above the form,
  so taking one later keeps the other's result. Nothing fits (small, no NIS2
  sector, no website): the trial link, and the NIS2 check offered anyway.
- **Deep links:** `?check=website` (straight to the scan; `?tool=website`
  kept), `?check=nis2`, `?site=acme.be` (field filled in), `?src=homepage`
  (on every funnel event and as the account's `recosa_source`). A direct link
  skips step 1; its result page offers the other check and "Not sure which
  rules apply? Four questions".
- **One account, both checks.** `pending_result` / `recosa_pending` now hold
  `answers` and/or `site` and the scope code (`size.sector.website.ai`);
  `tool` stays as the first check's label. Code asks `funnel.has_quiz` /
  `has_site`, never `tool`. The sign-up link carries `?scope=` too (app.py).
  **Delivery** (`funnel_delivery.deliver`): one email per check, each with its
  own flag (`recosa_quiz_sent`, `recosa_site_sent`) — the NIS2 result goes at
  confirmation, the website report once the site is proven, as before;
  `recosa_report_sent` is set when everything carried has gone, so
  `monitor_funnel.py` is unchanged and accounts flagged before today stay
  done. One lead row per check sent.
- **Client app, Your free check:** the rules that apply (from the scope), the
  website report and the NIS2 breakdown on one page, the check not taken yet
  offered in place and added to the same result. A website the crawler cannot
  read no longer stops the page before the NIS2 result.
- **Look:** recosa.eu's, as the login page (D-127) — Public Sans, navy, the
  top bar with "Back to recosa.eu", white cards, a step indicator. The styles
  are the public app's own copy: it cannot import `login_page` (which needs
  the full product's dependencies).
- **Database:** `record_funnel_event` accepts `check_landing` and
  `scope_completed` (`migration_d129_free_check_events.sql`).

Tested 28 Oct: AppTest end to end with the crawl stubbed — the four
questions, an in-scope company through both checks to one form, nothing
fits, `?check=website&site=&src=` then NIS2 added from the results,
`?tool=website`, `?check=nis2`; delivery (NIS2 at once, website report when
proven, one lead each, no repeat, old accounts untouched); the client page
with both checks, an unproven site, a website-only result. In the browser:
the four questions, the rules step, a real website check of recosa.eu
through to the form. The test runs wrote a few real funnel events
(check_landing, scope_completed, quiz_completed — `.env` is loaded by the
app). **Not tested:** a real sign-up and the two emails (it would create an
account), the deployed app (deploys from main on Streamlit Cloud). The NIS2
scope rules are draft copy, like the quiz (D-115): to review before
promoting them.

### D-130 — Marketing monitor: its finds were all flagged, not missing, 28 Oct

Reported as "Marketing never finds anything". It did: every relevant find
since early September was saved as `url_flagged` (55 rows, latest 23 Oct —
Google's location-data fine, the French supermarket cyberattacks, the EU's
fine against X), and the run log said "Saved 0". Mistral's premium search
returns almost only AP News and AFP. AP News sits behind Cloudflare, which
answers every automated request — browser-like or not — with 403 and
`cf-mitigated: challenge`; the article opens in a browser. AFP is on
`KNOWN_UNRELIABLE_DOMAINS`, or comes back as an internal id.

- `url_validation.check_url_reachable`: a Cloudflare challenge counts as
  reachable (`reason: bot_protected`). Trade-off: a non-existent AP link
  passes too, since the challenge comes before the page; items still go to
  the approval queue, and a real 404 elsewhere still fails. Applies to the
  regulatory monitor as well.
- Run log (`pages_admin/monitoring.py`): the outcome in each run's title
  ("3 new, 1 with a link to check", "nothing new", "nothing due"); a
  "Not relevant" figure (fetched, then judged off-topic), so Fetched 6 /
  Saved 0 no longer reads as a failure; 0 s shown as 0 s — the audit monitor
  has no subscriptions, so it ends at once, and the page printed "—" for 0.
- Not changed: the 55 rows already flagged stay flagged (mostly weeks old);
  the low yield — most of the nine searches return nothing in most runs, and
  the prompt asks for the past 48 hours only — is a separate tuning step.

Tested 28 Oct: the checker against a live AP article (passes, bot_protected),
afp.com (blocked), a 404 on recosa.eu (fails); the Monitoring page in AppTest
against the real run history.

### D-131 — AI Act Quick Check as S55, 3 Nov

An AI Act checklist as acquisition bait was on no sprint. It came up once,
in the S45 scope lock (22 Sept), as DPO Europe's gated 4-step AI Act
checklist emailing a PDF, and only that pattern was rejected — for the email
wall and the infrastructure it needed (email capture, PDF, domain
verification). S49 has since built exactly that infrastructure for the two
free checks, so the objection no longer stands, and the scope step added in
D-129 already flags the AI Act for every visitor who uses AI tools with no
check to send them to.

**Decided:** a third free check, the AI Act Quick Check, as S55, ahead of
the other After-beta sprints; S55–S67 shift to S56–S68. It reuses the NIS2
Quick Check's mechanics rather than a new engine: questions with answer
levels, score, locked breakdown, the one account form, an email per check
(a third `recosa_*_sent` flag), declared answers in the register against
the AI Act obligations already there (ai_01–ai_11). Deep link `?check=ai`.

**Before the copy quotes dates:** Art. 4 (AI literacy) and Art. 5 (banned
practices) apply from 2 Feb 2025, Art. 50 (transparency) from 2 Aug 2026 in
the Act as published; check what the EU's digital omnibus changed before
any deadline goes on the page.

### D-132 — S55 built: the AI Act Quick Check, 3 Nov

Built as D-131 decided, on the NIS2 Quick Check's mechanics rather than a
second engine. `funnel.py` now holds two questionnaires, `NIS2` and
`AI_ACT`, and every scoring function takes the one to use (NIS2 by default,
so S49's calls are unchanged). The AI Act questions carry their own four
answers each, worst to best — "nothing to do" answers ("or we don't use
any", "No" to AI in HR) score 3.

- **Eight questions**: knowing your AI tools (ai_09), AI literacy (ai_01),
  rules for using AI (no obligation: it is the AUP S61 writes), provider or
  deployer (ai_03), banned practices (ai_02), chatbots (ai_04), AI-made
  content (ai_06, ai_07), AI in hiring and HR (ai_11). Max 24; bands at 8
  and 16. Draft marketing copy, like the NIS2 questions: reviewed before
  it is promoted.
- **Public app**: `?check=ai` (also `aiact`, `ai-act`); the scope step adds it
  for anyone who answers Yes or Not sure to AI use, after the website and
  NIS2 checks; the result page and the one form handle any combination of
  the three.
- **Carried**: `ai_answers` in the pending result, `?aiact=` on the link into
  the client app (eight digits), kept by `merge_pending`.
- **Delivery**: its own email (`send_quiz_result(kind=AI_ACT)`), its own flag
  `recosa_ai_sent`, its own lead row (tool `ai_act_check`, answers in
  `leads.answers`). Migration `s55_ai_act_check` widens `leads_tool_check`.
- **Client app**: Your free check shows the AI Act result, offers each check
  not taken, and declares the answers in the register once per company
  (`ai_applied_to`, separate from the NIS2 `applied_to`).

**Test runs and live data.** The public app calls `load_dotenv()`, so a local
test that only *removed* `SUPABASE_URL` had it refilled from `.env` and wrote
real funnel events (18 rows, 3 Nov 15:54–15:55 UTC; the same happened on
28 Oct). The tests now set it to an empty string, which `load_dotenv` leaves
alone.

### D-133 — Free check redesign: one result per page, the visit kept, 3 Nov

Asked for after trying S55: the result appeared under the questions and the
page grew long; the results page pushed the other checks as hard as the
report. Agreed: the full report is the one main action, the other checks are
offered quietly — also on the detailed result pages.

- **One result per page.** A check shows its questions, then its result
  alone; "Change my answers" reopens them, pre-selected. The website check
  the same: the address field goes once the result is in ("Check another
  website").
- **Results page.** What applies (folded), one line per check taken with its
  locked teaser folded, then the account form; the checks not taken are one
  line of small links under it ("Also free — added to the same report").
- **The visit is kept in the address**: step, plan, answers, scope, the
  checked domain and its score summary — nothing personal, all validated on
  the way back. A reload used to lose everything (a new Streamlit session).
  The site's findings are not in the address: after a reload the summary is
  shown, and the report still comes by email.
- **A check after the form was sent**: no second form (a second sign-up with
  the same address does nothing); a login link that carries every result.
- **Checks taken in the app, or brought by "Log in instead", are emailed
  too.** `deliver()` now reads the profile as well as the metadata, and the
  app starts a delivery whenever a check is not sent (`unsent()`). This also
  answers the existing-account case from 28 Oct: logging in with a new check
  now sends it. Accounts flagged before D-129 are still not resent.
- **Every result email ends with links to the checks not taken** (straight to
  each, `src=email`). `FREE_CHECK_URL` sets the public app's address
  (default recosa-checklist.streamlit.app).
- **Client app**: the checks not taken sit under the results as "Complete
  your picture", folded.

Not changed: the marketing-consent wording still says "NIS2 and GDPR"; adding
the AI Act means a new `CONSENT_VERSION`, left to the copy review.

### D-134 — Four more questions: NIS2 13, AI Act 9, 3 Nov

Compared against the register's obligations, the quick checks missed duties
a director would recognise. Added, at the END of each list:

- **NIS2**: management accountability (nis2_12, Art. 20), registration with
  the national authority (nis2_11, Art. 3), logging and monitoring (nis2_13,
  nis2_15). The incident question now also declares the reporting procedure
  (nis2_03) and "measuring effectiveness" penetration testing (nis2_14).
  13 questions, max 39, bands at 13 and 26; "3 minutes".
- **AI Act**: human oversight (ai_12) — someone checks AI output before it
  reaches a customer or decides about a person. 9 questions, max 27, bands
  at 9 and 18.
- **Left out on purpose**: ai_05 (emotion recognition notice), ai_08 and
  ai_10 (provider duties), ai_13 and ai_14 (only once a use is high-risk —
  the full assessment's job).

**Old results keep reading.** Answers are one digit per question, saved in
links, accounts and leads. `legacy_lengths` (10 for NIS2, 8 for the AI Act)
lets a shorter result decode as the questions answered then; it is scored
out of those (20/30, not 20/39) and banded scaled to the full list, so its
band does not change. "Change my answers" reopens it with the new questions
to answer. Rule from now on: new questions go at the end, and the old length
is added to `legacy_lengths`.

### D-135 — One navigation on every check page, 3 Nov

Found on the live pages: with everything applying, each check page offered
only "See my result" and a faint "Skip this check" — no visible way on to
the next check before answering; the "Go back to" line only ever led to
"Which rules apply" (an earlier check appeared there only once taken), so
there was no way back to the previous page; and the last check's button
read "See my results" on a page that already was a result.

- **Checks bar** on top of every check page: each check of the visit, the
  current one marked, done ones ticked, any one a click away.
- **One way forward** at the bottom: "Next: the … →" once answered, or "See
  my full results →" when nothing is left; before answering, a visible
  "Skip to the … →" / "Skip to my results →". The quiz button is "See my
  score".
- **← Back: …** to the page before in the order of the visit (what applies →
  each check → results), on every check page and on the results page.
- **Links leave the frame**: "Back to recosa.eu" and "Log in to RECOSA" had
  `target="_self"`, which on Streamlit Cloud opens them inside the app's
  frame. Now `_top`.
- Checked: recosa.eu and the privacy policy answer 200; the deep links
  (`?check=website|nis2|ai`) go through Streamlit Cloud's cookie redirect,
  as every visit does.

### D-136 — Live walk-through of the free check, 4 Nov

Walked live in Chrome (src=claude_test, no account made): everything
applying → website check on recosa.eu → NIS2 skipped → AI Act → back to
NIS2 → results → reload. Checks bar, Next / Skip to / See my full results,
← Back, the results page, the address keeping the visit, and the links
(recosa.eu and Log in in the whole window; the login link carrying site,
scope and answers) all as designed. Three fixes from it:

- **Each page starts at its top.** Streamlit keeps the scroll position
  across reruns, so "Next" from the bottom of a check landed halfway down
  the next one. `_go()` now asks for a scroll to the top (a zero-height
  component scrolling the app's container).
- **The registration question has its own answers** (No / Not sure whether
  we have to / Started / Registered and kept current) instead of the
  "documented process" scale, which made no sense for it.
- **Form headline**: "a PDF of the website findings and how to fix them, and
  your AI Act breakdown" — the breakdown no longer reads as part of the PDF.

- **Pushes reach the shared modules.** After the push, the scroll fix
  (in `quiz/quiz_app.py`) was live but the registration answers (in
  `funnel.py`) were not: Streamlit Cloud reruns the entry script with the
  new code but keeps modules from the folder above as first imported, until
  a reboot — and a call into something new there would fail. `funnel.py`
  and `funnel_ui.py` now record their file's timestamp when loaded, and the
  public app reloads either one whose file is newer (or that predates the
  record) before using it.

Seen, left as is: the current check's emoji draws as a box in the checks
bar's navy pill on some systems (Public Sans has no emoji; the browser's
fallback varies).

### D-137 — The GDPR Quick Check, the fourth free check, 4 Nov

The website check only reads what GDPR shows on a site (privacy notice,
cookie banner); most of GDPR is what a company does behind it. A fourth free
check on the quick-check mechanics (`funnel.GDPR`, tool `gdpr_check`):

- **Ten questions**, each with its own four answers, worst to best: knowing
  your data (gdpr_03), legal basis (gdpr_02), suppliers' processing
  agreements (gdpr_05), data outside the EU (gdpr_11), people's rights
  (gdpr_07), breaches within 72 hours (gdpr_06), retention (gdpr_09),
  security of personal data (gdpr_20), staff awareness (gdpr_13), sensitive
  data, DPO and DPIA (gdpr_04, gdpr_10, gdpr_16). Max 30, bands at 10 and
  20, "2 minutes". Draft copy, like the others. Left to the website check:
  the privacy notice (gdpr_01); to the full assessment: legitimate interest,
  children's data, joint controllers.
- **Offered to every visitor**: GDPR applies to practically every company,
  so `checks_for` always includes it, after the website check. The "No free
  check fits your answers" branch could no longer happen and is removed.
- **Everywhere the others are**: `?check=gdpr`, `g=` in the address, `?gdpr=`
  on the link into the client app, `gdpr_answers` on the account, its own
  email (`recosa_gdpr_sent`) and lead row, Your free check in the app, and
  the answers declared in the register (`gdpr_applied_to`). The result email
  takes the regulation's name from the questionnaire (`kind["reg"]`).
- Migration `d137_gdpr_check` widens `leads_tool_check`.

### D-138 — S55 closed; the delivery job runs hours apart, 4 Nov

Real sign-up on the live app (4 Nov, 11:22 UTC): website, GDPR, NIS2 and AI
Act checks, one account — four emails, four lead rows with the consent, the
account flagged all sent. S55 closed.

Found in the same test: an account confirmed at 11:15 and not logged into
had received nothing hours later. `deliver()` is right (a dry run against
the live accounts would send all four); the job is not every 15 minutes.
GitHub runs scheduled workflows on a free repository when it has capacity:
Free Check Delivery ran at 00:25, 06:50 and so on — four to seven hours
apart. The app sends at once when the person logs in (the background
thread), so only those who confirm and do not log in wait. Fixed for good in
S50 (the server's own cron); before that, the confirmation link could log
the person in directly (a `token_hash` link, as for the password reset),
which sends at once.

### D-139 — The confirmation link logs the person in, 4 Nov

Follows D-138: people who confirmed and did not log in waited hours for
their free check emails. The "Confirm signup" email now links back as
`?token_hash=…&type=email` (template `deploy/email-templates/
confirmation.html`, pasted into the Supabase dashboard on Supabase Cloud).
app.py verifies it (`auth.start_email_confirmation`, `verify_otp` type
email) before the login screen: the address is confirmed and the person is
logged in, lands on Your free check, and its emails go out at once — and
one login fewer. An expired or used link falls back to the login screen
with a plain note; the older `type=signup` is accepted too. Supabase's
default link keeps working as before (confirms, then the person logs in).
On the S50 stack: `GOTRUE_MAILER_TEMPLATES_CONFIRMATION` in
`supabase.override.yml`, tested in the runbook's B11.

### D-140 — One look for the back office, the client app and the free check, 4 Nov

Reviewed against recosa.eu, the client app and the free check. The back
office had drifted from its own "same as client app" copy of the styles:
white on turquoise buttons (2.1:1, fixed in the client app as audit M12),
form and link buttons in Streamlit's default red, the sidebar contrast fixes
(audit C1-C3) missing, and "Inter" — a font neither app ever loaded, so both
showed the system font after a Public Sans login page. Its login reused the
client form, Sign up tab included.

- **Theme** (`.streamlit/config.toml`, read by all three apps): navy #003366
  as the primary colour and Public Sans for all text. Main buttons are navy
  with white text everywhere, as on recosa.eu (12.6:1); selected radios and
  checkboxes are navy too (the free check's were default red).
- **`brand.py`**: the client app's shell CSS (navy sidebar and its fixes,
  button shape, metric cards, width), now shared by the back office, and the
  site's "R" mark at the top of both sidebars.
- **Back office login**: the client login's look (`login_page.render_admin`),
  log in only. The Sign up tab says it is the back office and, for anyone
  looking for RECOSA, links to the client app (asked for, 4 Nov).
- **Page titles** plain and matching the menu (Home, Dashboard, Users, Audit
  Trail, Versions, Tickets, Feedback, Monitoring, Knowledge Base). Versions
  kept, as asked.

Checked in the browser: the back office login and its Sign up tab, Public
Sans, the free check's navy radios. Logged in (4–5 Nov): both sidebars, the
client app's Home and Documents, and all nine back office pages, the logo
gap included.

### D-141 — S50 waits; the Scaleway access is ready, 5 Nov

The move to Scaleway waits until closer to the beta, by choice: until then
the current setup costs next to nothing, while the instance would bill about
€45 a month from day one. Development continues first.

Ready, nothing created: an IAM application `RECOSA` whose policy `recosa-project` is
limited to the Recosa project (Instances, Block Storage, Object Storage),
plus organisation-level ProjectReadOnly in a second policy so `scw init` can
list projects (one rule cannot mix organisation and project scope). The
`scw` CLI on the dev PC, defaults fr-par / fr-par-1 and the Recosa project.
Checked: the key sees no server or container of the Evidara project, in any
region. The SSH key is added to the Recosa project (keys reach an instance
only when it is created).

Hosting stays one instance (D-67, D-68), not serverless containers. Self-
hosted Supabase keeps its data on disk and runs 24/7, and Streamlit keeps
each session in one container's memory, so scaling down or out logs people
out; once the instance runs, the apps on it cost nothing more. To keep costs
down until the beta: create it late, or power it off between work sessions
(only the disk and IP are billed). Size: PRO2-XXS (2 vCPU, 8 GB, about €41 a
month in Paris, 5 Nov), resizable later.

Found for S50: Scaleway blocks outgoing SMTP (25, 465, 587) on new
instances, so Supabase's emails go through Brevo's relay on port 2525
(`deploy/.env.example`); if Brevo's authorised IPs are on, the instance's IP
must be added. And Supabase Studio's telemetry must be off, so nothing goes
to Supabase Inc. — to check in the stack's settings during S50.

### D-142 — GDPR deletion moves out of S51 to S69; then S52 and S56, 5 Nov

By request. S51 keeps session hardening, the beta gate: a refresh or a
reopened page keeps the person logged in, and the PDF/ODT fallback (section
7). GDPR deletion becomes S69, for now after the other sprints; whether the
beta waits for it is decided when S69 is scheduled. After S51: S52 (document
branding), then S56 (enterprise routing + in-app messaging). S50 waits
(D-141).

### D-143 — S51: the login survives a refresh; PDF/ODT degrade to DOCX, 5 Nov

**Two causes, both fixed.** (1) The login lived only in `st.session_state`,
which a refresh, a new tab or a link opened later replaces with an empty
one. (2) Every auth client `auth.get_supabase()` created ran supabase-py's
auto-refresh timer: about an hour later it spent the single-use refresh
token in the background and kept the result, so the app's own refresh then
presented a used token (`refresh_token_already_used`, D-113) — and one
timer thread lingered per client. Clients are now made with
`auto_refresh_token=False, persist_session=False`, and one is reused per
token pair (`set_session` called Supabase on every call before).

**Stored login (`sessions.py`, `migration_s51_app_sessions.sql`).** The
browser keeps one cookie, `recosa_sid` (back office: `recosa_bo_sid`), with
a random opaque value — not a token. `app_sessions` keeps the Supabase
tokens behind it, Fernet-encrypted with `SESSION_SECRET`, under the SHA-256
of the cookie; RLS on, no policy, service role only; rows go with the
account. All tabs of a browser share the login, and a refresh is written
compare-and-swap, so a tab that loses the race takes the winner's tokens
instead of reusing a spent one (which Supabase answers by revoking the
login). Limits: client app 7 days, 24 h idle; back office 12 h, 4 h idle.
Logout deletes the row (the cookie opens nothing after that) and clears the
cookie; a password change ends the logins in other browsers. A reopened
page is not recorded as a sign-in (D-128's trail).

The cookie is written by script (`st.html`, `SameSite=Lax`, `Secure` on
https), so it cannot be HttpOnly — hence an opaque id, not a token. On the
S50 server it can become an HttpOnly cookie set by a server route
(`st.App`). Switched on by `SESSION_SECRET` and `SUPABASE_SERVICE_KEY`;
without them the apps behave as before.

**PDF/ODT fallback.** `document_generator._convert` checks for LibreOffice
first (`office_available`, `OfficeUnavailable`) instead of failing after a
subprocess error, and drops the dead `/mnt/skills` paths. The DOCX was
already kept when conversion failed; now the Documents page and the
template generator's summary say why the PDF is missing and that the Word
file is complete.

Tested locally, logged in (5 Nov): the cookie is set at login; a reload,
a direct page URL and a second tab stay logged in; the audit trail shows
the one sign-in only; logout in one tab clears the cookie and the row, and
the other tab is at the login page on its next load. Store tests against
the database: wrong app refused, swap refused on stale tokens, idle row
removed, tokens never in plain text.

**Streamlit Cloud does not pass cookies on to the app** (5 Nov, live):
`st.context.cookies` is empty there, so the first live reload found no
login although the cookie was set. The cookie is now written and read by a
components-v2 bridge in the browser (`sessions.bridge`), which reports it
back to Python; `st.context.cookies` stays the fast path where it works
(locally, and on the S50 server). Three consequences, all handled: the
bridge's answer cuts the running script short, so the resume writes its
"tried" mark last; a tab with no cookies on its connection waits for the
answer ("Opening RECOSA…", a login link after 4 s) instead of drawing the
login page; and the page a tab was opened on is read once from the address
and opened once the login is known (`auth.go_to_requested_page`) — which
also takes a link opened while logged out to its page after login.

Tested live (5 Nov, Chrome): login, reload, a second tab, a direct
`/documents` link, Log out (row gone; the other tab at the login page on
reload); the back office reopened on `/versions` with no login. Not yet
tested: a refresh after the hour's token expiry in a browser.

### D-144 — S52: document branding, theme only, 5 Nov

Each company can put its logo, main colour, font (Arial, Calibri, Georgia,
Times New Roman, Verdana) and a footer line on the documents RECOSA
generates for it — Word, the PDF and ODT made from it, and Excel. Set on the
Company profile page, *Document branding*, with a preview and a sample
document to download. Theme only, as D-09 set out; templates stay free of
presentation (D-10): `build_docx` and `build_xlsx` read a
`doc_theme.DocTheme`, the template text never does.

Decided with the user, 5 Nov:
- **Professional, Advisory and Enterprise.** Starter sees what it does and
  an upgrade prompt; its documents use the house style, even if a profile
  was saved under a higher plan earlier. The plan read is the company
  owner's (`doc_theme.owner_tier`), so team members get the same result.
- **A branded document's footer** carries the company's line, the date and
  the review disclaimer; "Generated by RECOSA · recosa.eu" is left out.
- **The house style is RECOSA navy #003366** for titles, headings and
  table headers (white text), replacing the old navy-and-purple; Excel
  headers were turquoise, now navy.

`brand_profiles` (migration_s52_brand_profiles.sql): versioned,
append-only — a save is a new version; RLS lets those who may edit the
company add one and everyone with access read them. Each document records
the version it was built with in `documents.brand_profile_version` (there
since S25, now filled), so a regenerated document's different look is
explained by the data. Logos are normalised to PNG, at most 1200 px wide
(Pillow), and kept in the private `compliance-files` bucket under
`branding/<client_id>/`.

Readable whatever the colour: heading text is darkened until it reads on
white (4.5:1); table headers keep the colour as chosen, with white or
near-black text, whichever reads better (gold #FFD700 gives #867000
headings and dark header text).

Tested: Word with and without branding (fonts, the logo in the page header,
the header fill, the footer), rendered to PDF and checked by eye; Excel
header colours; the page section in its three states (Starter,
Professional without branding, saved). Live (5 Nov): the section on
Company profile, and a profile saved by the user for creagent (version 1,
#0D1B2E, Arial); a document built from that saved row came out branded,
footer without RECOSA. Not yet tested: generating a document from the
Documents page with branding on (the Chrome connection dropped).

### D-145 — S56: routing and in-app messaging, 5 Nov

No scope note existed beyond the title. Agreed with the user, 5 Nov: all
four parts, for every plan with a team (Professional, Advisory, Enterprise —
wherever more than one person works on a company). Alone on a company,
nothing new is shown.

- **Assign to a person.** An action-plan task (its `finding_key`; tasks
  include document reviews and incident deadlines) or an incident can be
  given to someone who may edit the company. The Action plan shows *Handled
  by*, an *Only mine* filter, and *Open* (the task with its person, its
  comments and Dismiss); an incident has a *Handled by* panel. Home shows
  "N tasks handled by you". History is append-only (`assignments`, newest
  row current) and every change is in the audit trail.
- **Routing rules.** On the Team page, per company: a default person for
  GDPR (and cookies), NIS2, EU AI Act, Documents and records, Incidents
  (`routing_rules`; admins set them). A task that was never assigned goes to
  its area's person when the action plan is next built; a task given back
  by hand stays unassigned; a new incident goes to the incidents person.
  Rule assignments are written with the service role (a read-only viewer can
  open the page that routes them). In an Enterprise group each company —
  each division — has its own rules.
- **Comments** on a task or an incident (`item_comments`). Everyone with
  access may comment, read-only included: a question from the auditor or
  the DPO is discussion, not a change. A comment tells the person handling
  it, earlier commenters, and anyone picked in *Also notify*.
- **Inbox** (`app_pages/inbox.py`, `notifications`): assignments, comments
  and mentions across every company, newest first, unread count in the menu;
  *Open* switches to the company and opens the task or incident. Written
  with the service role, each person reads only their own. The email
  (`send_inbox_nudge`) is content-free (D-05) and sent only when a person's
  inbox goes from empty to not empty; it needs NOTIFY_ENABLED, which is off
  on Streamlit Cloud today.

Modules: `work_items.py` (logic), `work_items_view.py` (panel, rules).
Migration `migration_s56_routing_messaging.sql`.

Tested: the access rules in a rolled-back transaction (owner assigns, sets a
rule, comments; cannot write a rule-sourced assignment; a stranger sees and
writes none of it; no app user can write a notification); task areas; the
Action plan without and with a team, the panel, the rules and the Inbox
rendered with stubbed data. Live (5 Nov, Talentrix AI, ff@recosa.eu as
contributor): the Team rules, the Action plan column and filter, giving a
task, a comment, two notifications written. Not yet: the colleague's side
(their Inbox). Fixed on the way: disabled navy buttons were invisible (the
forced white label on Streamlit's pale disabled style).

### D-146 — An invited colleague chooses their own password, 5 Nov

Asked for by the user: inviting someone gave them access but no way in — no
password, and the only route was the sign-up form for new customers, which
asks for a plan and starts a trial of their own (and counted them as a
trial in the funnel). Now, inviting an email with no RECOSA account creates
the account at once (Supabase `generate_link` type invite; the
on_auth_user_created trigger makes the profile, no plan and no trial,
`signup_source = invite`), and the invite email's button is a one-time
"Choose my password" link (`?token_hash=…&type=invite`). app.py takes it
through the password-reset path: logged in, then "Welcome to RECOSA —
choose your password", then into the company. Nobody else sees or sets the
password. An existing account gets the usual "Log in".

The Team page shows "Invited — hasn't chosen a password yet" until the
person first logs in, with *Resend invite* (a fresh link; type recovery for
an account that exists but was never used). While NOTIFY_ENABLED is off no
email goes out: the page says so and suggests "Forgot your password?" with
that email, which Supabase sends itself. It never shows the link — whoever
holds it could log in as them. Same for group invites.

Tested live end to end (5 Nov, NOTIFY_ENABLED switched on by the user):
ffon@recosa.eu invited to Talentrix AI, email received, "Choose my password",
landed in Talentrix AI. The account is confirmed and logged in, a
contributor of Talentrix AI, `signup_source = invite`, no trial, no company
of its own, nothing in the funnel's sign-ups. A first invite sent while the
app still ran with emails off (ffo@recosa.eu) reached Brevo as nothing at
all — the Team page's warning is the only trace, as designed.

### D-147 — S57: LinkedIn drafts go to Buffer, 6 Nov

The back office's Monitoring page has written LinkedIn drafts since S17
("Copy and paste into LinkedIn"). Each draft, in the regulatory and the
marketing feed, now has *Send to Buffer*: the admin chooses, each time, to
add it to a channel's queue (Buffer's next free slot), schedule it for a
date and time (Brussels), or save it as an Idea in Buffer to finish and
publish there. The text sent is the draft as edited on the page, saved back
as the item's draft; LinkedIn's 3,000-character limit is checked. Decided
with the user, 6 Nov: Buffer rather than LinkedIn's own API (posting to a
company page needs LinkedIn's Community Management review; Buffer handles
the connection), both feeds, the choice per post. No free-form posts.

`buffer_client.py`: Buffer's GraphQL API (api.buffer.com, a personal API key
as Bearer — Buffer → Settings → API; BUFFER_API_KEY in the back office's
secrets). Docs read 6 Nov: `createPost` with `schedulingType: automatic` and
`mode: addToQueue` or `customScheduled` + `dueAt` (UTC); the API has no post
drafts, so "draft in Buffer" is an Idea (`createIdea`, per organisation).
Errors come back as HTTP 200 — a MutationError `message`, or top-level
`errors` (UNAUTHORIZED, RATE_LIMIT_EXCEEDED); 429 with Retry-After. Every
send is logged in `social_posts` (migration_s57_social_posts.sql; service
role only) and listed under the box. Only the marketing text of a post goes
to Buffer, never client data (D-05).

Tested with Buffer's answers faked: channels (LinkedIn first), queue,
scheduled (09:00 Brussels → 08:00 UTC), a MutationError, an Idea, an
UNAUTHORIZED error, a 429; the box without a key, with a key, scheduled
and Idea.

Same day, after the user added BUFFER_API_KEY: (1) the Marketing feed
crashed (the box was called with a `user_id` that tab never defined; the
box reads the admin from the session); (2) `regulatory_updates` had no
`linkedin_draft` column, so regulatory drafts had never been stored since
S17 — added; (3) Buffer does have post drafts after all (`saveToDraft: true`,
examples/create-draft-post), so "draft in Buffer" is a draft on the chosen
channel, not an Idea; (4) the key is cleaned of spaces, line breaks and
quotes before use. The 401 was the credential type: Buffer offers personal
API keys and *app clients* (OAuth client id/secret); RECOSA needs the
personal key. With it, tested live 6 Nov: the channels listed (two LinkedIn
pages, creagent and recosa-ai), a draft of "Europe employs more people in
compliance than in R&D" saved on recosa-ai, logged with Buffer's id, nothing
published. The box now picks RECOSA's own LinkedIn channel by default (the
first one listed was creagent's). Not yet tried live: queue and schedule,
which publish.

*Rejected (6 Nov, with the user) — posting to LinkedIn directly.* A company
page needs LinkedIn's Community Management API (a reviewed Standard tier
that can be refused), a page admin's authorisation renewed about every 60
days, and a queue and scheduler of our own (LinkedIn publishes at once;
reliable timing only after S50). Revisit only if Buffer's limits bite (3
channels and 10 queued posts per channel on the free plan) or post
statistics are wanted in RECOSA — and start the LinkedIn review early then.

### D-149 — LinkedIn posts: plain text, the source, a real RECOSA mention, an image, 6 Nov

Found by the user on the first real sends: the drafts were Markdown
(`**🚨 …**`), and LinkedIn shows the asterisks; Buffer passes text as it is.
`linkedin_post.py` now makes the post Buffer sends:
- **Plain text.** Bold, italics, code, [text](url) links and list dashes are
  converted; "#" is never touched (hashtags pass on LinkedIn — asked for).
  The prompt also asks for plain text, "RECOSA" spelled exactly, and no
  source or link of its own.
- **The source, chosen per post:** "Source: <link>" in the post, or the
  source's name in the post and the link in the **first comment**
  (`metadata.linkedin.firstComment`, 1,250 characters) — a link in the post
  is widely believed to cut reach. Or no source line.
- **A real RECOSA mention.** Typing "@RECOSA" in the text, or the page URL,
  stays plain through the API; Buffer's LinkedIn `annotations` work (tested
  by the user with a draft in Buffer's API Explorer, 6 Nov): id `129854326`,
  entity `urn:li:organization:129854326`, link, localizedName RECOSA,
  vanityName recosa-ai, start and length. Every standalone "RECOSA" (and
  "@RECOSA") becomes one; positions counted in UTF-16 code units, as
  JavaScript counts (an emoji is two) — confirmed on a live draft.
- **An image** when the link is in the comment (no link preview then): a
  1200×627 RECOSA card with the headline, uploaded to the public
  `social-images` bucket (Buffer fetches images by URL; there is no upload).
  Not the article's own image: it belongs to its publisher.
The box shows exactly what LinkedIn will get and the first comment before
sending. Tested offline: the conversions, both source modes, the mention
positions after an emoji, the request sent to Buffer, the card, the box. Checked live by the user, 6 Nov: a draft on recosa-ai with
an emoji before RECOSA — the mention on exactly "RECOSA", the card attached,
no Markdown left.

**The first comment needs a paid Buffer plan.** On the free plan Buffer
does not post it, so with "link in the first comment" the post carries the
source's name and the link is not published. Kept as built, by the user's
choice: it works as soon as RECOSA moves to a paid plan. Until then, use
"Source: link" when the link matters. The box defaults to "Source: link" and
warns when the comment option is picked, until BUFFER_PAID_PLAN = "true" is
set in the back office's secrets; then the comment is the default again.
**S57 closed.**

### D-148 — S58 closed (it became Evidara); S63 becomes Localization, 6 Nov

By the user. **S58** (monitoring sources + competitive monitoring) is not
built in RECOSA: it became Evidara, a separate SaaS tool in development.
RECOSA keeps its own regulatory and marketing monitoring as it is. The
part of "monitoring sources" that RECOSA still needs — the regulators and
sources of a new country — goes with that country's localization.

**S63** was *Dutch language support*. It becomes **Localization**: a
language is per country (nl-BE differs from nl-NL, fr-BE from fr-FR), so
documents, wording and interface are keyed by locale, kept apart from the
jurisdiction whose law applies. Every country added goes through a
checklist — languages, regulators, law, breach channels, local sources,
company registry, templates reviewed by a local lawyer, interface and
emails, commercial terms, support. The user expects it to be more than a
translation sprint, and it is: it changes how templates and labels are
keyed. Scope note in 3b; a scope lock (fallback rule, migration of today's
`fr` and `nl` templates, first slice) comes before building.

### D-150 — Back office review; the quick fixes first, 9 Nov

The user asked for a review of the back office (function, UI, UX) with a
list before any change, and named eight points: a company list with
subscription history, a user table kept for managing accounts, "Free
account" shown where a trial was expected and no editable trial end, a ⋮
row menu instead of "select the row in a dropdown below", locked fields
shown as locked, the audit trail as a sortable table, whether the Versions
page is live, and open tickets on the dashboard. The review added about 30
findings. Chosen order: quick fixes, then the subscription model and a
Companies page, then a shared table component, then the monitoring
clean-up.

**Quick fixes, done 9 Nov** (af9588a, c198b44, 7aea5d2), checked live:
- *AI usage was mostly not recorded.* Monitoring and embedding rows used the
  system sentinel UUID as `user_id`, a foreign key to `auth.users`; every
  insert was refused and only printed. Fixed in `log_token_usage`; chat
  routing, monitoring formatting, LinkedIn drafts, KB embeddings and the
  marketing agent are now logged too (`log_mistral_usage`), priced per model
  (`_MISTRAL_PRICES` — an estimate; translation runs on Small). Usage before
  9 Nov stays incomplete.
- Dashboard: chats counted per company (they were per owner, so all five
  showed 15), open tickets, trials running and ending; Home shows open
  tickets.
- A trial set by an admin had no end date and so never ended. It now always
  gets one (14 days by default), editable to extend it, logged.
- Tickets show the sender's company and email; only admins can be assigned.
- Audit Trail: an account event is written once per company; the admin view
  shows it once, as a sortable table with who, period and event-type filters.
- Versions compares requirements.txt with what runs; `cryptography` and
  `Pillow`, imported directly but never pinned, are pinned (50.0.2, 12.3.0).
- Knowledge Base summary read once and cached (three Qdrant reads per load).
- Sidebar: material icons. The two August test tickets closed.

**Open from the review:** plan and status are per person, not per company,
and have no history (points 1–3: scope lock first; prepares S46); the table
component with a row menu, sorting and locked fields (points 4–6, both apps;
weighs on S67); monitoring duplicates, bulk actions and the backlog (39
regulatory and 11 marketing pending, 50 marketing links flagged).

### D-151 — S70: the customer account holds the plan, with a dated history, 9 Nov

By the user, from the scope lock (3b): the plan, status, trial and contract
contact belong to a **customer account** — the contracting party — with one
or more companies under it, and every change is a dated period in an
append-only history. For **Advisory, the consultant's account holds all
their client companies** (the consultant pays, as today). The **contract
contact is typed in** by an admin and can be someone without a login (a
CFO), optionally linked to a user. Built **now, as S70** (S59 since D-152); S46 (Stripe)
plugs payments into it later. "Business" in the review meant Professional:
the four plans stay. Proposed in the scope lock and open to correction:
Enterprise's account holds the group; one trial per account; changes take
effect when made.

*Built 9 Nov.* Migration `migration_s59_accounts.sql` applied (4 accounts,
5 companies linked, one period each). Checked: 19 logic checks against a
stand-in database; on the live database in a rolled-back transaction, a
period cannot be edited or deleted, only closed once, and a new company
gets its creator's account; row security lets a colleague read their
company's account and nobody write. Both apps checked live. Deploy lesson:
the client app kept the old `database.py` in memory even after a reboot
(D-116 again), so `fresh_modules.refresh()` now reloads our shared modules
when their file is newer than the copy in memory, first thing in both apps.

### D-152 — S70 becomes S59, built now; S59–S69 move one higher, 9 Nov

By the user: build the customer accounts sprint as S59 and push back every
sprint after it. Renumbering table in section 3. Now: S60 Skills matrix,
S61 AI Act inventory, S62 AI deployer pack, S63 Annual report, S64
Localization, S65 RoPA checks, S66 Cookie Policy granularity, S67
Compliance heartbeat, S68 Streamlit alternative, S69 Import existing
documents, S70 GDPR deletion.

### D-153 — The shared table: sort, a ⋮ menu per row, locked shown with why, 9 Nov

From the back office review (D-150, points 4–6). `table_view.py` is a
components-v2 table (like the S51 cookie bridge): click a column title to
sort (dates as dates, empty cells last); click a row to open it; the ⋮ menu
at the end of each row lists what can be done with it. An action that isn't
available stays in the menu, greyed, with a lock and the reason, and
`locked()` shows a field that can't be edited, with why — point 5's "show
it, don't hide it". The menu's actions open Streamlit dialogs; the page
decides what each does.

Live 9 Nov (45280a2) in the back office: Companies (change plan or status,
extend a trial — locked unless on trial or ended —, contract and billing;
history and people tabs), Users (open, change role — your own locked —,
open their account, send the invitation again — only if never signed in),
Audit Trail (sortable; filter on a row's company). Checked live: sorting,
the menu with a locked item, a dialog opened and closed without saving.

**Client app, same day** (71b5725, a486fc8): Action plan (menu: open, Fix
it — locked when there is no page for it —, dismiss), Obligations, Incidents
(the list and the incident team), Risk assessments, Inventory (systems,
activities, controllers; "add new" is a button above the form instead of a
mode radio), Group and Activity use `table_view`. Checked live on creagent:
every page loads its table with no error; a task opens on click and closes
with Cancel. Group not seen live (no group exists yet). Bug found and fixed
live: the component could hand back the previous click on a later run, so a
cancelled task reopened; each click now carries its time and is acted on
once.

**Found by the user, same day (d280081):** below a table of more than a few
rows, the detail opened out of sight and a click seemed to do nothing. On
Monitoring, a click or "Review" now opens the item in a large pop-up with
the same controls. Everywhere else a panel opens under the table, the page
scrolls to it (`table_view.focus(key)` at the top of the panel). Checked
live: the Monitoring pop-up opens and stays closed once closed; Companies
and the 43-task Action plan land on their panel.

**Tickets, same day (396e689):** the queue is the shared table — priority,
status, subject, sender, category, context, severity, opened, updated — in
queue order until a column is sorted (priority and severity sort by rank:
a cell can now be "(shown, sort key)"). Click a ticket to open it; its ⋮
menu also assigns it to you or marks it resolved without a reply (locked,
with why, when already so). Checked live (columns, empty filter) and
locally with the 3 real tickets.

**Dashboard and Monitoring tabs, same day (aadd5b9, e2a204a):** the
Dashboard's companies are a sortable table (documents, gap checks,
questions, AI cost, flag; ⋮ opens the account on Companies) instead of a
row of metric boxes each. Monitoring's Sources tab: a source's ⋮ switches
it on or off, or deletes it after a confirmation. Run history: one row per
run; a click shows its breakdown in a pop-up. The shared table now shows
times in Brussels time (it showed UTC) and sorts on UTC. Checked live:
creagent 43 documents / 7 gap checks / 8 questions; 9 sources; 30 runs, a
run's pop-up with its per-source breakdown. With this, every list in the
back office and the client app that had a "select below" is the shared
table (BO review point 4 closed).

### D-154 — Monitoring: repeats stopped at intake, the queue as a table, bulk rejects, 9 Nov

From the back office review (D-150). The EDPB feed re-lists news reworded
("fined … EUR 100 000" / "… 100 000 EUR"), and the monitor skipped only an
identical title from the same source, so both copies reached the queue.
`dedup.py` decides "same item": the same words in any order, or a Jaccard
similarity of at least 0.85 on titles of four words or more. Both monitors
now skip a repeat of the same source's recent items (45 days, any status)
before the AI summary, so a repeat costs nothing. Across sources a shared
story is not a repeat, except for skip_if_covered sources as before.

The review queue (both feeds) is the shared table — severity, status,
title, source, published, found, and which item a row repeats — with the
review below for the clicked item, unchanged. Bulk actions only reject: the
repeats, items found more than N days ago, or a chosen set. Approving stays
one by one because it can email clients, publish to the Pulse and feed the
knowledge base. Live 9 Nov (2f1b6b5): 39 regulatory and 11 marketing items
pending; the two EDPB repeats are marked; nothing was rejected — the
backlog is the user's to clear.

**Scraper fixed the same day.** The two scraped sources (ENISA, APD/GBA)
gave the first 15 links of their news page, which on both sites are the
navigation menu: ENISA's topics and APD's "Register of processing
activities", "Prior DPIA consultation" reached the queue as news since June.
`monitor.parse_scrape` now keeps only links under the listing page's own
path (ENISA /news/<slug>, APD /professional/news/2026/…), reads each item's
date (ENISA's `<time datetime>`, APD's date in the URL) so the freshness
checks work, decodes HTML entities in titles, and reads the page in the
right encoding. Checked against both live sites: 11 ENISA and 3 APD news
items, each dated. The 11 menu pages already in the queue (9 ENISA topics,
2 APD pages) were rejected (status only; reversible).

### D-155 — Knowledge Base: two documents never retrieved; edit and delete broken, 9 Nov

Found while moving the page to the shared table. Retrieval matches a
document's country exactly (EU, plus the company's country), and the
upload form offered NL, DE and LU as lower-case "nl", "de", "lu". Two
documents carried a lower-case code and were invisible: **the Belgian NIS2
law in French (22 passages, "be") for every Belgian company, and 10 of the
CNIL's 47 passages ("fr") for French ones** — the page showed codes in
capitals, so nothing looked wrong. Both fixed in Qdrant; ingest, edit and
retrieval now upper-case the code. Checked: a Belgian NIS2 question in
French gets the Belgian law in 4 of its 5 supplementary passages; a French
company does not.

Editing or deleting a document from the page failed: the Qdrant cluster
refuses a filter on an unindexed field (strict mode), and `source` had no
index. Added to `rag.ensure_payload_indexes` and created (all six indexes
reported "created").

The page (2ffa5d3): the documents in the shared table, sortable; a row's ⋮
menu edits (pop-up) or deletes (pop-up with a warning) it; the Edit and
Delete tabs and their "select document" boxes are gone. Checked live: 30
documents, no lower-case country, the edit pop-up opens on the Belgian law;
nothing saved.

### D-156 — KYC details at company setup; FR lookup finished; NL and LU by VAT number, 9 Nov

By the user: the back office must show everything the client was asked for,
and KYC needs the full address and a phone number. Decided with the user:
required **at company setup**; the **EU VAT register (VIES)** for the
Netherlands and other EU countries (free; KvK's paid API not now); a
**company phone plus an optional direct phone** for the person.

- `clients`: address_street, address_postcode, address_city, phone,
  vat_number; `profiles.phone`. registered_address stays the text the
  documents print, composed from the three address fields
  (`database.compose_address`); `missing_kyc` says what a company lacks
  (the VAT number is optional: not every company is VAT-registered).
- Lookup (`company_registry`): FR accepts SIREN or SIRET — the registered
  office is the address, the SIRET's own site is shown for reference; the VAT
  number is derived (FR + key + SIREN; BE + enterprise number); NL, LU and
  the other EU countries go to VIES by VAT number (name and address for
  most; Germany and Spain never give them: the form says to fill in by
  hand). Checked live: Danone (SIREN and SIRET, VAT FR27552032534), Retinens
  (BE), a Delft and a Mamer company (NL, LU), a German number (valid, no
  details), an invalid NL number.
- Company setup asks street, postcode, city and the company phone
  (required), the VAT number and a direct phone (optional), prefilled by the
  lookup. Netherlands and Luxembourg are now offered as company countries,
  with a note that documents follow EU-level rules for them until
  Localization (S64) adds their authorities and rules.
- Company profile: the same fields, editable; a company saved before 9 Nov
  gets its old address split as a starting point.
- Back office, Companies: a KYC column per account; the "Companies and
  people" tab lists each company (legal name, number, VAT, address, phone,
  KYC) and its ⋮ "All details" shows everything the client entered —
  identity, office and contacts, activity, data-protection contacts.

The six companies created before today have no structured address or phone;
the back office shows them as missing for KYC until their owners save the
Company profile.

### D-157 — S50 started: the deployment checked against today's app, the Scaleway resources as a script, 9 Nov

By the user ("prepare the Scaleway production environment"). Checked
against the app as it is now: every setting the code reads is in
`deploy/.env.example` except BUFFER_PAID_PLAN, added; the server's crontab
matches the five GitHub Actions jobs; the image (Python 3.12, LibreOffice,
DejaVu fonts for the LinkedIn card) runs every module; the copy scripts
carry the three storage buckets with their public flag; the sign-up and
reset email templates are in place (invitations use RECOSA's own email).
The runbook's measurements and secrets list are brought up to date.

Runbook steps A3–A5 are now `deploy/provision.sh` (scw CLI, the
Recosa project's IAM application): security group (SSH from the admin IP
only, 80/443 TCP and 443 UDP), flexible IPv4, the instance (Ubuntu 24.04,
default BASIC3-X2C-8G, 40 GB), a private backup bucket. Dry run by default;
it refuses any project but Recosa; re-running reuses what exists. Prices
read from Scaleway 9 Nov: BASIC3-X2C-8G €0.059/h (≈ €43/month),
BASIC3-X4C-8G €0.079/h (≈ €58), plus disk and IP (≈ €3–4 each).

Nothing is created until the user approves. Still the user's: payment
method in place, the bucket's 35-day expiry rule, the backup API key (A6),
DNS records at Hostinger (A7), the Brevo SMTP key (A8), the GitHub deploy
key (A9).


### D-158 — S71 scoped: CRA reporting on the incident clock, 10 Nov

By the user, after ENISA launched the CRA Single Reporting Platform (11
Sept 2026). The CRA's reporting duty already applies to manufacturers. The
rest of the CRA applies from Dec 2027. So only Art. 14 is scoped now: a
CRA track on the S53 clock, with early warning 24 h, notification 72 h, and
a final report 14 days after a fix (vulnerability) or one month after the
notification (severe incident). It adds the users notice, a coordinator
CSIRT per country, and drafts in English (the SRP takes English only).

There is no SRP API, so the drafts are pasted into the portal by hand, as
for GDPR and NIS2. The EUR-Lex text did not load; check Art. 14 against
the OJ before the build. Five open questions are in the scope note. The
first decides everything: does any client make products with digital
elements?


### D-159 — S60 built: skills matrix and training register, 10 Nov

By the user ("go for s60"). Built to the S55-era scope (section 3b) with
four choices made while building:

- **Sessions, not loose records.** `training_sessions` + `training_attendance`
  instead of one `training_records` row per person: one training given on
  one date to many people is what the attestation describes, and recording
  it once is what a client will actually do.
- **Five requirements, reference data** (`reference_values`,
  `training_requirement`): GDPR awareness (who handles personal data),
  NIS2 awareness (all staff), NIS2 management body (Art. 20(2)), AI literacy
  (AI users, Art. 4), AI oversight (Art. 26(2), from 2 Dec 2027). Refresh
  12 months, labelled as RECOSA's default: the law says "regular".
- **The register derives** gdpr_13, nis2_09 and ai_01 from the matrix
  (`training_rules.verdict`), and links them to the Training page. ai_01
  leaves the acknowledge list. With no people recorded, nothing is derived
  and the client's own statement still counts, so the statement box stays.
- **Documents as PDFs** (reportlab, like the incident file), not through
  the template engine: both are built from register data with nothing to
  word, so they are not in the document register.

Reminder: `monitor_training.py`, weekly (GitHub Actions and deploy/crontab),
emails the company owner at most every 30 days when someone is not trained,
lapsed or lapsing within 60 days. Content-free (D-05), NOTIFY_ENABLED gate.

Migration `migration_s60_training.sql`, applied 10 Nov. Tests:
`test_training_rules.py`. Walked through locally the same day on creagent:
a person, a session and its attendance saved; the matrix, the register
(gdpr_13 derived "in place") and the action-plan task followed. Fixed from
it: the register said "worked out from your systems" for training, "All 1
people", zero counts in task details, and five summary cards too narrow to
read (now three per row). Test data removed.


### D-160 — S61 built: the AI Act inventory in three layers, 10 Nov

By the user ("go for s61"). Built to the 3b scope ("AI Act system
inventory (three-layer)"), with these choices:

- **No second list of systems.** An AI system is an inventory system with
  `ai_role` other than 'none'; its role is the default for its uses. New
  tables: `ai_models`, `ai_system_models`, `ai_use_cases`. Role and risk
  attach to the use case.
- **The risk class is worked out, never entered** (`ai_rules.classify`):
  Art. 5 practice -> prohibited; Annex III area without a valid Art. 6(3)
  exception -> high (profiling defeats the exception); an Art. 50 trigger
  -> transparency duties; everything answered "no" -> minimal. An
  unanswered Art. 5 or Annex III question keeps the class unknown (D-60).
- **Art. 25(1):** own name or trademark, substantial modification or a
  changed purpose makes the use's role "provider", whatever was entered.
- **Deployer intake only.** Annex I (safety components, Art. 6(1)) is not
  asked; the page says to ask the provider.
- **Reference data:** `ai_annex_iii_area` (8) and `ai_prohibited_practice`
  (10, with the two Digital Omnibus additions from 2 Dec 2026).
- **Register:** ai_02, ai_03, ai_06, ai_07, ai_08, ai_09, ai_10, ai_11 and
  ai_12 are derived from the inventory and tracked on the AI inventory page.
  ai_06/07/08 become "not applicable" when every use answers no. ai_04/05
  stay with the transparency notice document. The human overseer (ai_12) is
  a person from the S60 Training page.
- **Tasks:** AI systems with no use described, uses still to assess,
  prohibited uses (blocking), high-risk uses with no overseer (due 2 Dec 2027).

**Found during the walk-through: `fresh_modules.py` did not reload the
register.** Pages import obligation_view, which was not on the reload list,
so after a deploy the old register kept running: S60's training verdicts may
not have reached the live app until a reboot. The register and its sources
are now on the list.

Migration `migration_s61_ai_inventory.sql`, applied 10 Nov. Tests:
`test_ai_rules.py`. Walked through locally on creagent (Google Analytics
marked as AI for the test, then put back; the use case and model deleted).


### D-161 — S62 built: the AI deployer pack, 10 Nov

By the user ("ok go"). Three documents on the template engine (Tier 1, D-01),
EN and FR, drafts for counsel (`template_seed_ai.py`):

- **AI acceptable use policy** (`ai_acceptable_use`): approved tools and
  uses from the AI inventory, one row per use; personal data allowed only in
  a tool whose DPA is signed (Systems page); AI systems with no approved use
  listed as not to be used; prohibited uses excluded; the Art. 5 list from
  reference data; data never to enter; who approves new tools.
- **Human oversight policy** (`ai_human_oversight`): each high-risk use you
  deploy, its overseer (S60 people) and whether their oversight training is
  current; gaps stated, not hidden (the BCP precedent); Art. 14(4) duties,
  Art. 26(5) escalation, 26(6) logs, 26(7) workers when relevant.
- **AI transparency notice** (`ai_transparency`): the uses people meet
  directly and what each means for them (Art. 50(1), (3), (4)). Was written
  by the LLM since S28; now templated. The LLM path stays reachable through
  TEMPLATE_DOC_TYPES (D-11).

*Rejected: prose inserts as in the NIS2 pack.* They are listed and nudged
for every client, AI user or not. The only new input is
`clients.ai_policy_owner` (who approves new AI tools), set on the AI
inventory page; the two policies block until it is.

The two policies map to no obligation (DOC_TYPE_REGULATIONS: EU_AI_ACT):
ai_01 and ai_12 are evidenced by the Training page and the AI inventory, and
scoring the policies would mark every AI Act client red for documents the law
does not prescribe.

No NL bodies, like every other template: that is S64. Templates loaded
through the API (`load_template_docs.py`, same upserts and checks as the seed
SQL), since this machine has no SQL client. fresh_modules now also reloads
the document engine.

Tests: `test_template_ai.py` (both languages, all three). Generated against
creagent's live data by script, nothing saved: the notice rendered, the two
policies blocked on the policy owner as intended. Checked in the app: the
three types offered with their caption; the policy owner saved, but the page
showed the old value (it read the cached company), now read fresh.


### D-162 — S63 scoped and built: the annual compliance report, 10 Nov

By the user ("ok", after the scope was summarised). The 3b note ("Bilan")
predated most of what it reports on; scoped against what exists now:

- **For management, over a period.** Chosen on the Documents page, default
  the last 12 months. Statuses are **as at the generation date**: RECOSA keeps
  no history of obligation statuses, so a status "at the start of the
  period" or a trend would be invented. Events are those **dated in the
  period**: documents put in force or replaced (`client_documents`),
  incidents and how many notifications went late (the incident clock's own
  deadlines), training sessions and coverage today, actions opened and
  closed (`task_events`), regulatory changes notified (`client_alerts`).
- **One computation of the statuses.** The page runs
  `obligation_view.load_state` and passes the verdicts in, so the report and
  the Obligations page cannot disagree. `TS.generate` and
  `generate_templated_document` gained an `options` argument for this.
- **Sign-off on paper.** A table for the management body's names and
  signatures; putting the report in force on the Compliance record records
  that it was adopted. No in-app sign-off workflow.
- **Not in scope:** comparison with the previous period (once there is a
  previous report to compare with), NL (S64), and French names for
  obligations and document types — the catalogue is English-only, so a
  French report names them in English, as elsewhere.

Found with live data: the register can hold many rows for one adoption (28
for one policy on one day at creagent). The report shows one line per
document, language, event and day.

Tests: `test_template_report.py`. Generated against creagent's live data by
script with the Obligations page's own statuses (GDPR 68 %, NIS2 47 %, AI
Act 6 %), nothing saved; the page's period inputs checked in the app.


### D-163 — S64 scope lock: locales for documents, the country checklist, nl-BE first, 10 Nov

Decided with the user (three questions, 10 Nov):

1. **First slice: the locale model for documents, the per-country checklist,
   and the templates in nl-BE.** Interface translation (about 800 inline
   strings, no translation layer yet) and the Netherlands/Luxembourg country
   data are later slices of S64.
2. **nl-BE templates are released as drafts flagged for review** — translated
   from the reviewed EN/FR text and marked "draft translation, not yet
   reviewed by a Belgian lawyer", the status every template already carries
   (DRAFT FOR LEGAL REVIEW). Replaced by the reviewed text when it exists.
3. **One French text, marked valid for fr-BE and fr-FR.** Split per template
   only where the wording really differs.

**The locale model, first slice.** A document's locale is its language plus
the company's country (`clients.country`): a Belgian company's Dutch
document is nl-BE. `document_languages` stays a list of languages, so
nothing keyed by language today (activity texts, wording inserts) moves.
Each template version declares the locales it is valid for
(`document_template_versions.locales`): en -> {en} (any country), fr ->
{fr-BE, fr-FR}, nl -> {nl-BE, nl-NL}. **nl-NL = nl-BE for now** (the user,
later the same day): one Dutch text serves both until a Netherlands text is
written; the rule below then applies to it. **Generation never borrows across
countries:** a Dutch document for a Dutch company fails with "no template for
nl-NL" rather than using the Belgian text (the D-83 principle).

*Not yet:* a second text in the same language (nl-NL beside nl-BE) needs the
one-in-force-per-language index widened to per-locale; done when the first
such text exists.

**The country checklist** (the ten items of the 3b note) is stored per
country (`country_checklists`), BE, FR, NL and LU, with an honest status per
item, and shown in the back office.

**Not translated by RECOSA: the DPA.** Its body is the Commission's
standard contractual clauses, reproduced verbatim (S26A). The Dutch must be
the official Dutch text from the Official Journal, not a translation; until
it is loaded, a Dutch DPA is reported as unavailable.

**Built the same day (first slice):**
- `document_template_versions.locales`; `template_store.document_locale`
  and a strict check in `load_template_version` (`test_locales.py`).
- `country_checklists`, BE/FR/NL/LU with an honest status per item, and the
  back office *Countries* page (not yet viewed: the back office needs its own
  login).
- Dutch labels: 190 reference values and every document table (NIS2, DPIA,
  privacy, AI pack, report).
- 13 templates in Dutch, `templates/nl_BE/*.md`, loaded with
  `load_template_nl.py`, which refuses a file whose fields, conditionals or
  tables differ from the live English text, or that lacks the draft banner
  ("Conceptvertaling — nog niet nagekeken door een Belgische jurist").
  Generated for creagent from live data by script: 12 of 13 render in Dutch,
  the DPA is reported unavailable for nl-BE. Remaining English in the output
  is the company's own activity text not yet translated (already a task).
- Reviewing: a Belgian lawyer reviews the 13 files (and the 190 labels),
  removes the banner, and the loader is run again.

**Next slices of S64:** interface and emails (a translation layer for about
800 inline strings), Netherlands and Luxembourg country data (authorities,
channels, sources), the official Dutch SCC text for the DPA.


### D-164 — S64 interface slice: a translation layer, French first, 10 Nov

By the user ("Yes, French first"), after finding that the Account page's
interface language changed almost nothing.

- **`i18n.tr`**: the English text is its own key (gettext style), so code
  stays readable and an untranslated string shows in English, never blank.
  Catalogue `i18n/fr.json`, reloaded when it changes. Language: the user's
  `profiles.ui_language`, put in session state by app.py on every run; kept
  apart from document languages (D-75, D-163). Named `tr`, not `_`: pages
  reuse `_` as a throwaway name at module level.
- **`i18n_tools.py wrap`** wrapped 1,052 literals across app.py, the 24
  pages and the shared widgets (titles, captions, buttons, labels, help,
  placeholders, tabs, menu titles) mechanically, refusing to write a file
  that no longer parses. **`extract` / `missing`** list what needs
  translating; 880 strings were translated into French (Belgian-neutral
  wording, "vous", the GDPR's French terms). Left in English on purpose:
  brand names and internal labels.
- **Not yet translated:** strings built at runtime (f-strings, status and
  label dictionaries, messages assembled from parts), the back office, the
  login page, the free check (quiz app) and the emails. They come next in
  this slice, by hand: `tr("… {x} …").format(x=…)`.
- `test_i18n.py` checks every French entry keeps the English placeholders,
  bold markers, colour tags and headings.

Checked: every page loads without error in English after the wrapping;
French not yet viewed in the app.


### D-165 — S64: the interface in Dutch, and links in the reader's language, 11 Nov

By the user ("if fr ok, go for NL and all local links where needed").

- **Dutch interface:** `i18n/nl.json`, the same 889 strings as French
  (Belgian Dutch, "u"). Choosing Nederlands on Account now changes the
  screens; German and English fall back to English. `test_i18n.py` checks
  both catalogues and that they cover the same strings.
- **Local links:** a link is read as `<key>_<lang>` before `<key>`
  (`template_store.build_values`, `incident_rules.authorities`), so a
  document or a notification screen in Dutch links to Dutch pages. For
  Belgium, loaded 11 Nov: the APD/GBA home page in nl/fr/de/en, its breach
  pages in nl/fr; its portal per language is the one each language version
  of its own site links to (the portals refuse automated visits). Added the
  missing Dutch filing notes. France: CNIL's English page. **Not localized:**
  the CCB and Safeonweb (they refuse automated visits; check by hand), and a
  CNIL breach guide link (not confirmed, so not added).
- The incident notification block now shows the authority's own "how to
  notify" page and is translatable (it was English f-strings).
- `migration_s64_local_links.sql` records the data change.


### D-166 — Runtime-built text translated; the catalogue translates on read, 11 Nov

By the user ("Yes, convert them"), after the live check showed task titles,
counters and catalogue names still in English on Dutch and French screens.

- **`i18n_tools.py wrapf`** turns f-strings in Streamlit calls into
  templates: `f"Action plan ({n})"` -> `tr("Action plan ({len_tasks})")
  .format(len_tasks=…)`, with readable placeholder names; 192 converted, plus
  the task titles and details of the action-plan producers (tasks.py,
  training_rules, ai_rules). **Task keys are never wrapped**: the first run
  wrapped `_finding`'s key too and was reverted; the tool now takes only the
  title and detail arguments.
- **The catalogue translates on read** (`obligations._Translated`):
  `DOCUMENT_TYPES[x]`, `REGULATION_LABELS[x]`, an obligation's `["title"]`
  and DOC_CATALOG labels return the reader's language; `dict(obj)`,
  iteration and items() keep the stored English, so keys, scoring and
  pickling do not change. Documents use the document's language instead:
  the annual report, the xlsx/docx titles (`raw=True` /
  `i18n.translate(text, lang)`); the audit-log summary stays English.
- Label dictionaries also used by documents (AI risk classes and roles,
  training audiences and formats) are translated at the page, not at the
  source, so an English document never picks up the reader's language.
- Placeholders: a translation may leave one out (`.format()` ignores unused
  arguments — an English plural "s"), never add one; test and merge check
  enforce it.
- 259 new strings in French and Dutch: 1,148 per catalogue.


### D-167 — The language we write to people in, visible in the back office, 11 Nov

By the user ("make sure the lang parameter is available where needed, e.g.
companies and users: we need to know in which language we communicate").

- **A person:** `profiles.ui_language` is both their interface and the
  language RECOSA writes to them in. Back office *Users*: a Language column,
  and the setting editable in the person's panel (they can still change it
  on their Account page).
- **An account:** new `accounts.language`, the language for contract,
  billing and account mail; empty means the owner's language. Back office
  *Companies*: a Language column ("(owner's)" when inherited), editable in
  Contract and billing; each company's document languages in its table; each
  person's language in People.
- `i18n.person_language` / `account_language` are the single place to ask.
  **Not yet used by the emails**: sign-up, reset, alerts, reminders and
  nudges are still English; translating them is the next item, and they
  will read these two functions.


### D-168 — Emails in the reader's language, 11 Nov

By the user ("Yes, the emails").

- **Who reads what:** each recipient's `profiles.ui_language`, looked up by
  address inside `email_sender` (`languages_of` / `language_of`), so a
  caller with only an address needs no change. A caller that knows better
  passes `lang`.
- **Incident alert and reminder:** a team can mix languages, so one email
  per language group (each still sees who else was told). A team member
  with no RECOSA profile reads the company's first document language. The
  reminder's deadlines are built per language: `incident_rules` gained
  Dutch labels and a Dutch `describe_left`.
- **Invite:** someone who has used RECOSA reads their own language; a new
  colleague the inviter's, which also becomes their interface language
  until they change it (`database._invite_language`).
- **Regulatory alert:** the frame (severity, "What to do", buttons) is
  translated; the alert text itself is written once, in English.
- **Website audit:** the email is translated; the PDF stays English.
- **Not translated, on purpose:** the free-check result email
  (`send_quiz_result`) — its scores and advice come from the free checks,
  which are still English; a French frame round English results reads worse.
  It moves with the free-check app.
- **Not here:** the Supabase sign-up and password-reset emails are templates
  in the Supabase dashboard; translating them needs per-language template
  logic there. `account_language` has no reader yet: there is no billing
  email.
- 57 strings in French and Dutch (1,293 per catalogue);
  `test_email_language.py` renders every email in each language with Brevo
  stubbed.


### D-169 — The incident page in the reader's language, 11 Nov

Found while doing D-168: the Incidents page asked `incident_rules` for its
deadline labels and countdowns in English, whatever the interface language.

- Deadlines, countdowns, the time zone, the "assess in step 3" warning, the incident table,
  the first-hour steps, the timeline and the team table now follow the
  interface language (French and Dutch).
- Team roles, alert settings and the assessment choices stay English in
  `incident_rules` and in the answers stored (the decision summary in the
  record is English, as before); they are translated where shown.
- The notification drafts keep their own language choice (English or
  French, from the company's document languages); the incident file PDF is
  unchanged.
- The status "Open" is now "Ongoing": "Open" is also the button, and French
  needs "Ouvert" for one and "Ouvrir" for the other.
- 79 strings; 1,372 per catalogue.


### D-170 — Client companies and monitored companies, 11 Nov

By the user: "Client companies are the ones we need to know in detail …
There's no business relation between RECOSA and the monitored companies."

- **The client company is the account** (chosen over flagging one company:
  a consultant may not monitor their own firm in RECOSA). `accounts` gained
  legal name, legal form, company number, country, street, postcode, city
  and phone (`migration_s64_client_company.sql`); it already had the VAT
  number and the contract contact.
- **KYC applies to the client company only:** legal name, country, street,
  postcode, city, phone (`database.KYC_FIELDS`); VAT and company number
  optional. The 9 Nov KYC on every company is gone.
- **Monitored companies:** the companies in an account. Their address and
  phone are optional again, in the company setup and on Company profile.
- **When the customer is asked:** before requesting a plan (subscribe page:
  the request buttons wait for it) and on Account, for the owner
  (`client_company_view.py`), with "copy from a company you follow" for an
  SME that monitors itself. Never for the trial.
- **Back office Companies:** two tabs. *Client companies* (one per account,
  KYC column on the account, a Monitored count); a click opens a pop-up of
  its monitored companies with all their details; the ⋮ menu opens the
  account (client company and contract, subscription, history, people).
  *Monitored companies*: every company with its client and what we know.
- Backfill: an account that monitors itself (its only company, or the one
  named like the account) got that company's identity. creagent.be did;
  only its phone is missing.
- `test_client_company.py`. 25 strings in French and Dutch.


### D-171 — The EU baseline on the Countries page, 11 Nov

By the user ("there's no en baseline … en_EU locale?").

- Not an `en-EU` locale: English documents carry `en` with no country, which
  already means "valid for every country"; `en-EU` would only fit companies
  set to "EU" and break the no-borrowing rule (D-163).
- Instead an **EU** row in `country_checklists`, first on the page as
  "EU baseline (English)": what every country falls back to — English
  documents and interface, EU law, EU bodies and sources, VIES lookup.
  Breach notification is not applicable (always national). 6 of 10 ready.
- The 10 Nov source notes were wrong and are corrected: CNIL is monitored
  (FR); the CCB news and advisories feeds are configured (BE).
- `migration_s64_eu_baseline.sql` (data, applied).


### D-172 — Production on Scaleway, dev stays where it is, 12 Nov

By the user ("upload to Scaleway production … keep the current one as dev
… least expensive settings", then "take care of it by yourself").

- **Two environments.** Production: one Scaleway instance in Paris,
  `app` / `admin` / `check` / `api.recosa.eu`. Dev: unchanged
  (Streamlit Cloud, Supabase Cloud, Qdrant Cloud, GitHub Actions).
- **Cheapest that works:** DEV1-L (4 vCPU, 8 GB, x64, shared CPU),
  ≈ €31/month + 40 GB disk and IP ≈ €38. Uses 1.9 GB with everything up.
- **Clean start:** schema plus reference data only (templates, catalogues,
  reference values, countries, sources, regulatory feed, buckets) —
  `deploy/migrate/migrate_reference.sh`. No accounts or test data, so the
  two environments never email the same people. Knowledge base copied
  (4,900 points, Qdrant 1.18.2 as on the cloud).
- **Supabase changed since the 27 Oct runbook** (pinned at commit
  6fcdcdca): Kong became Envoy (`api-gw`, still answering to `kong`),
  Logflare optional, and its `.env` sets COMPOSE_FILE — which silently
  disabled our override, so the pooler and gateway would have been public.
  Fixed: the override names `api-gw`, `supabase_env.py` lists it in
  COMPOSE_FILE; REALTIME_DB_ENC_KEY is 16 characters; the new asymmetric and
  opaque keys come from Supabase's `add-new-auth-keys.sh`. Checked: only
  22/80/443 public.
- **Outside the dumped schemas, recreated:** the `on_auth_user_created`
  trigger and the three storage policies (as on dev).
- **Code on the server without GitHub access:** the deploy key was refused
  by the permission check; the code goes over as a `git bundle` from the
  dev PC. `update.sh` (git pull) therefore needs the bundle step until a
  deploy key is added by the user.
- Empty settings now fall back to defaults (`AUDIT_IP_*` crashed on `""`).
- Jobs on, except `monitor_marketing.py` (marketing stays on dev).
- **Still the user's:** the Brevo SMTP key (sign-up and reset emails), the
  backup API key (A6; the CLI's key has no IAM rights) and the bucket's
  35-day rule, the Framer site's links.

---

## 5. Constraints and gotchas

Hard-won. Each cost real debugging time.

### PostgREST
- **No `GROUP BY`.** Aggregate in Python; convert to a Postgres RPC at scale.
- **Partial unique indexes cannot serve as `ON CONFLICT` arbiters** (error
  42P10). Use a real `UNIQUE` constraint.
- **`st.query_params.pop()` does not exist** on `QueryParamsProxy`. Use a
  guarded `del`.

### Postgres
- `UNIQUE NULLS NOT DISTINCT` requires **Postgres 15+**. Without it, NULLs are
  distinct and duplicate global rows slip through the constraint that matters
  most.
- Migrations must be idempotent: `DROP CONSTRAINT IF EXISTS` before adding.
- Service-role client (`get_supabase_admin()`) for writes that must bypass RLS.

### Streamlit
- **Streamlit Cloud reinstalls from `requirements.txt` on every reboot** —
  including reboots triggered by merely saving a secret. An upstream release
  can take both apps down at an arbitrary moment.
- `starlette` is pinned `<1.4`: Starlette 1.4 added a required
  `thread_minimum_size` kwarg to `GZipResponder.__init__()` that Streamlit's
  subclass does not pass, producing 500s on health checks before any app code
  runs. **Remaining packages are still unpinned. Pin before beta.**
- `database.py` uses lazy Streamlit imports (`_st()`) because a module-level
  `import streamlit` broke the GitHub Actions cron.
- Navigation `PAGE_CONTEXT` must key on `pg.url_path`, **not** `pg.title` —
  titles are display strings and the Support title becomes "Support (2)" when
  replies are unread.
- `st.data_editor`'s session-state delta uses **positional** indices that
  survive across reruns. Diff by ID against the returned frame instead; see
  `inventory_store.diff_by_id`.

### Brevo
- **Click tracking cannot be disabled on transactional sends** (campaigns
  only; long-standing refused feature request). Links are rewritten through
  `sendibt3.com`. Mitigation is anonymous tracking in Brevo settings — clicks
  counted but not linked to a contact.
- Reply notifications throttle on the 0→1 unread transition, and **the unread
  check must run before the insert** or the new message is itself the unread
  one and every reply looks like a repeat.

### Ingestion
- EUR-Lex blocks automated fetching. Manual PDF download → Colab upload.
- Qdrant collection is `regulations`, not `complai_kb`. Needs
  `QDRANT_COLLECTION` in Streamlit secrets.

### Codebase hygiene
- A global find-and-replace on one file while leaving 13 call sites intact
  creates a self-consistent but broken definition that **fails loudly at
  module-level imports and silently inside bare `except` blocks for weeks**.
  Bare `except` blocks are a debt item.
- Admin BO auth lives entirely in `admin_app.py`; pages in `pages_admin/` must
  not carry their own guards.
- Cruft accumulates — unused packages, duplicate admin modules. Clear at sprint
  boundaries.

### Added Oct 2026
- **Brevo's IP blocking came back three times** (22 and 26 Oct). Approving
  one address in Brevo is not the same as switching the blocking off; only
  the main switch on Security → Authorised IPs fixes it. Every refusal is
  logged as "Brevo refused …: 401 … unrecognised IP address".
- **Brevo's "authorised IPs" must stay off** while the apps run on
  Streamlit Cloud, which has no fixed outbound IP. With it on, every send
  fails with 401 "unrecognised IP address" (D-116).
- **After a push that changes several modules, reboot the client app** on
  Streamlit Cloud. It can reload `app.py` while keeping an older imported
  module in memory, and fail on an import that exists in the new code.
- **Never name the page folder `pages/`.** Streamlit then runs page files
  directly whenever `st.navigation` hasn't been called yet in that run,
  bypassing `app.py`. The pages live in `app_pages/` (D-116).
- **Insert-then-read-back fails RLS when the SELECT policy depends on a row
  that doesn't exist yet** (message_threads → support_tickets). Generate
  the id client-side and insert with `returning=minimal` (D-116). The admin
  account hides this class of bug: `is_admin_user()` passes every policy.

### Added Sept 2026

**A condition that reads a field is a dependency on that field continuing to be
written.** Six instances so far, all the same shape — a change made where the
name matched rather than where the behaviour lives:

1. The templated preview block in `pages/documents.py`, written in S25 when
   `cookie_policy` was the only templated document, described the cookie vendor
   list and called `_load_vendor_rows` unconditionally. S26 added two registers
   and S26A a DPA; all three inherited a caption about systems "marked as
   setting cookies" on documents that read neither.
2. The legacy `dpa` LLM intake, asking for a vendor name to satisfy an
   obligation that D-40 had made operational.
3. `seed_from_catalogue`'s guidance note tested `retention_period` — once the
   catalogue stopped writing it, the branch would have fired for *every*
   seeded activity.
4. The S27 adoption panel was added to the LLM generation branch only, so every
   templated document silently had no way to be put in force.
5. A blanket replace of `.order("created_at")` in `database.py` hit all seven
   call sites; five belonged to other tables that legitimately have that column.
6. Declaring an `st.Page` without adding it to `st.navigation` — fails
   silently, no error, just an absent link. `PAGE_CONTEXT` is a third place.

**When a doc_type joins `TEMPLATE_DOC_TYPES`, check every `if use_template:`
branch.** They describe whichever document was there first.

**Streamlit: a button nested inside a button-gated block can never fire.**
Streamlit reruns the whole script on every interaction. A block gated on
`if generate:` is True for exactly one run; clicking a button inside it starts a
new run where `generate` is False, the branch never executes, and the panel
disappears. Same family as widgets inside `st.form`. Controls belong in sections
that render on every run.

**Streamlit: a module in `pages/` must not share a name with a root module it
imports.** `pages/register.py` importing `register` resolved to itself, because
Streamlit puts a page's own directory on `sys.path`. Silent until runtime, and
the traceback points at the import line rather than at the collision.

**Do not nest `st.columns` inside an already-narrow column.** Two buttons placed
inside the narrowest of six left the second with nowhere to render, and it did
not appear at all.

**`datetime.utcnow()` returns a naive datetime that claims to be UTC without
recording it.** Written to a `timestamptz` column with no offset, Postgres
interprets it as the connection's timezone. Use `datetime.now(timezone.utc)`.
Rows already written cannot be reliably corrected — the offset they were meant
to carry was never recorded.

**`save_activity` sends every allowlisted column, `None` where absent.** Fine
for nullable columns, fatal for `NOT NULL` JSONB ones. `diff_by_id` guards with
`if c in edited_df.columns`; `save_activity` does not.

**Structured data can be half-set in ways prose cannot.** A value with no unit,
a unit with no value, an unrecognised code. Seed self-checks gained rules for
each; a half-set period renders as a bare number or vanishes.

**A column whose meaning depends on a sibling column** (D-65). Not the same as
the list above — nothing was left behind by a widening assumption. Two writers
independently chose a reasonable meaning for a shared field and neither could
see the other. Watch for it wherever a `*_subtype` or `*_kind` column exists.

**A state change the interface does not show is indistinguishable from data
loss.** Retiring rather than deleting protects the data. It does not protect the
person looking at the screen, and was never meant to.

**`packages.txt` makes availability depend on Debian mirror health inside
someone else's base image.**

8 Sept 2026: both apps down. `apt-get` failed on an expired
`bullseye-security` release file in Streamlit Cloud's container — nothing to do
with RECOSA's code, unfixable from the repo, and unaffected by rebooting.
Platform-wide; other apps reported the identical error the same morning.

`packages.txt` contains one line, `libreoffice`, and it is genuinely needed:
`document_generator.py` shells out to `soffice` for both PDF and ODT
conversion. So it cannot simply be deleted.

Two consequences to act on:

1. **PDF/ODT conversion has no fallback.** `convert_docx_to_pdf` raises
   `RuntimeError` when `soffice` is absent. A system-package failure therefore
   takes out document delivery rather than one output format. DOCX and XLSX are
   pure Python and would survive — the code should let them.
2. **Second infrastructure outage of this class**, after the Starlette break.
   Both took both apps down at once, and neither was caused by RECOSA. See the
   hosting question below.

### Streamlit session state — three failures in one hour, 8 Sept

All three surfaced while entering data through the S26C inventory form. Each
looked like a different bug and all three are the same mechanism.

**Adding a column means updating the write allowlist AND the read select.
Neither fails loudly.**

Three instances, all with the same symptom — a field the client filled in
renders empty, and nothing errors:

1. `data_source_codes` missing from `_load_inventory`'s activity select, so the
   Art. 14 disclosure could never render.
2. The S26C retention columns, same select.
3. `rto_minutes` / `rpo_minutes` / `recovery_note` missing from the systems
   select, so a continuity plan printed "non défini" for every system while the
   values sat in the database.

`load_activities` and `load_systems` use `select("*")` and are unaffected;
`_load_inventory` names its columns for size. **Both places, every time:**
`SYSTEM_EDITABLE` / `ACTIVITY_EDITABLE` for the write, `_load_inventory` for
the read.

**Two flags cannot express three states.** Twice in one sprint.

1. The DPO section had `has_dpo_advice` and `dpo_not_consulted`. A designated
   DPO whose advice had not been recorded either way matched neither, so the
   section **vanished entirely** — which reads as "Art. 35(2) does not apply
   here", the one thing it does not mean.
2. The BCP had `has_recovery_objectives` and `has_unset_objectives`, which
   could both be true — see below.

Where a fact has three states, count them before writing the flags. The
disappearing case is the dangerous one: a contradiction is visible, an absence
is not.

**A newline inside a DOCX table cell is collapsed.**

`"\n".join([controls, measures])` rendered as "Nothing Nothing" — two answers
to two different questions, run together into what reads like a stutter. Label
and separate explicitly inside a cell; the converter will not do it.

**Flags that can both be true will both render.**

The BCP declared `has_recovery_objectives` and `has_unset_objectives`
independently. With no objectives set anywhere, both fired: "some systems show
no objective" immediately followed by "no objectives have been set for any
system", contradicting each other in consecutive paragraphs.

Conditionals do not nest (see below), so a template cannot express "this one
unless that one" — which means **mutual exclusivity has to be computed in the
code**. `has_some_unset` now requires both some set and some unset.

**CHECKLIST ITEM, not an explanation.** This has now happened **four times**:
the inventory translation boxes, the activity selector, the S27 adoption
control, and the S29A wording page — the last of them built three hours after
this entry was written.

*Every `st.text_input`, `st.text_area` or `st.selectbox` that carries a `key`
AND whose value is ever set programmatically must have that key popped from
session state before the rerun.* Grep for `st.session_state[` near a widget
key; if the widget's own key is being assigned, it is already wrong.

Knowing the mechanism is not sufficient. The rule has to be checkable.

**`value=` is IGNORED once a widget key exists in session state.**
The per-language name and purpose boxes rendered empty on first load,
registering their keys with empty values. After a save the freshly drafted
translations were passed as `value=` and silently discarded — the boxes stayed
blank while the database held all three languages, correct and complete.

Self-perpetuating and destructive: on the NEXT save an empty box took the
clear-on-empty branch, deleting the translation, which the drafting then
regenerated. **Every save destroyed and rebuilt the same text**, which is why
it never left `machine_unreviewed` no matter how many times it was saved.

Fix: drop the per-language widget keys in the save handler so they
re-initialise. Any widget whose `value=` is expected to change after a rerun
needs its key cleared, or it will not.

**You cannot assign to `session_state[k]` when `k` is a widget key
instantiated in the same run.** It raises `StreamlitAPIException`. The save
handler now writes `inv_act_keep`, which the selectbox reads as an `index=`,
leaving the widget's own key untouched.

**A button nested inside a button-gated block can never fire** — recorded
earlier with S27, same root cause: the branch is True for exactly one run.

*The pattern:* Streamlit's session state takes precedence over the arguments a
widget is called with, in both directions. Anything that needs to change
programmatically after a rerun has to go through a key the widget does not own.

### Chesterton's fence — twice in one session

**The selector `pop()` was a workaround, not sloppiness.** The activity form
cleared `inv_act_select` after every save. It looked gratuitous and was
removed; it existed because assigning to that key raises. The removal produced
the exception the `pop()` had been avoiding.

**The nesting constraint was documented at the top of the file it governs.**
`template_renderer.py` states that conditionals do not nest and why. S28 nested
twice anyway.

Both are the same error: existing code doing something that looks needlessly
indirect, where the indirection is load-bearing. **When code is oddly shaped,
find out why before straightening it.**

### Note on attribution

Five bugs in the inventory form in one hour, four of them introduced in this
session. The form has accumulated per-language columns, two-phase structured
retention, a source multiselect and translation-on-save, all on a layout built
for a flat activity record.

Each fix worked. The reason they kept coming is that the page now does
considerably more than it was designed to. **That is the argument for S32**,
and it is a better one than "the interface needs polish".

Also worth recording: two of the three friction points reported by the user
were real bugs and only one was framework behaviour. Reaching for "that is
just Streamlit" was the wrong instinct twice.

**An absent value has no status to read, so a check built on status cannot see
it.** Third instance this session.

1. **D-60** — `template_languages=None` means "not checked", not "none exist".
2. **`data_source_codes` empty** means "not recorded", never "from the data
   subject". A privacy policy must not assert Art. 13 on a blank field.
3. **The task register was blind to missing translations.** The producer read
   `translation_status`, which only exists for text that HAS been drafted. An
   activity with no French text at all produced no finding — so the task list
   said "nothing outstanding" to a client whose French policy was rendering
   English.

The third is the worst of the three because it was **reassuring**: an empty
task list is read as good news. And the missing translation is the more serious
of the two findings — an unconfirmed draft still renders in the right language,
whereas a missing one falls back and the document silently carries text the
reader cannot read.

**Where absence is meaningful, check for the absence, not for a marker of it.**

**A wrong obligation id fails silently.** Every set and dict keyed by
obligation id — derivations, acknowledgements, tracked — classifies an unknown
id as the default and reports nothing. `ai_04` was written where `ai_01` was
meant and the only symptom was an obligation getting the wrong control.
`obligation_register.check_ids()` returns ids named in the module that are not
in the catalogue; empty is the pass.

**The EEA test is a country list, not `country != "EU"`.**

The inventory stores real country codes. A test of `!= "EU"` treated `BE` as a
third country and would have told a Belgian client their Belgian payroll
provider was an international transfer — **a Chapter V finding, in a published
privacy policy, about processing that never leaves the country.** It had not
surfaced only because the seeded systems were recorded as `EU`.

One definition in `obligation_register._EEA`, imported by `template_privacy`.
The UK is deliberately outside: adequacy makes a Chapter V transfer easy to
justify, not something other than a transfer. An unrecorded country counts as
inside — absence of a country is an inventory gap that `readiness()` already
reports, not evidence of a transfer.

**Fourth nesting occurrence, and the fix that finally works is composition.**

S30 nested `{{#if:has_authority_url}}` inside `{{#if:needs_consultation}}` —
the same mistake as S28, in a codebase where it is documented at the top of the
file it governs.

What changed this time: instead of flattening the instance, `authority_line` is
**composed in code** — "Name (url)" or "Name" — so the template needs one merge
field and no conditional at all. There is nothing left to nest.

*Removing the opportunity beats remembering the rule.* Four occurrences of the
same error suggests the rule is not the problem. The same trick applies
wherever a name-plus-optional-URL pattern appears.

**Conditionals do not nest, and `template_renderer.py` says so at the top of
the file.**

S28 nested twice — `has_non_processor` inside `has_recipients`,
`has_public_source` inside `has_art14`. The non-greedy match ends the OUTER
conditional at the INNER closing tag, so the leftover markers survive into the
document.

The generator's unresolved-syntax warning caught it. Without that check a
published privacy policy would have carried `{{#if:has_non_processor}}` in its
body. The second nesting had not fired yet and would have failed identically
the moment a public source was recorded — a latent instance of the same bug.

The constraint is deliberate and stated: nesting is where template languages
become programming languages, and these bodies are reviewed by lawyers rather
than developers. **The condition belongs in the code, where it can be tested.**
Both were flattened by computing flags that imply their parent.

*The constraint was written where it should be. It was read past.*

**A ✅ in a handover is a claim about what was believed, not about what is on
disk.** Two of four ✅ items in the S26A handover were carried from intent
rather than from the file. Verify against the file — including handovers
written by Claude.

---

## 6. Commercial model

*Effective when S45 ships.* **Superseded 13 Nov (D-174) — kept here as the
original design, not the live pricing.** S46 (credits, metering, Stripe) was
never built: see the S46 row in the roadmap table. The live app has no
credit tracking, no top-ups, and no per-plan usage limit — every customer
gets unlimited usage on every plan today. The trial is **14 days**
(`database.TRIAL_DAYS`), no read-only extension, no automatic deletion at
day 14 (deletion is S70, not started). The table and rules below are what
was designed for S46, for when it's eventually built — not what recosa.eu's
pricing page or the app currently say. The website's pricing copy was asked
to drop the credits/top-up/audit-limit wording the same day, to stop
advertising enforcement that doesn't exist.

| Plan | Monthly | Credits | Annual | Top-up |
|---|---|---|---|---|
| Starter | €49 | 100 | ~€490 | €0.40/credit |
| Professional | €149 | 500 | ~€1,490 | €0.25/credit |
| Enterprise | Contact us | — | — | — |

Annual is ~15–17% off, framed as "2 months free". Credits refresh **monthly
even on annual billing**, to prevent hoarding and dumping. Top-ups price at the
standard per-credit rate regardless of plan term, valid 12 months. Upgrade
monthly→annual any time with proration; downgrade only at period end.

7-day free trial → 7-day read-only extension → data deletion at day 14.

**For Starter and Professional the user *is* the company** — no client
selector. The multi-client selector is Advisory-only (S47).

---

## 7. Open questions

| Question | Blocks | Notes |
|---|---|---|
| ~~Does S34 come before S28?~~ | — | **Resolved 8 Sept: no. D-70.** Document generation needed a regulation filter, not regulation-aware allocation. **Revisited 18 Sept: brought forward of the beta gate anyway, for unrelated reasons — D-96.** |
| ~~Task register — which number?~~ | S60, S62, S26C | **Resolved: part of S29.** No longer unnumbered. |
| Systems grid purpose granularity | S66 | `st.data_editor` has nowhere to review a per-language draft. Detail form, or accept single-language, or drop from the Cookie Policy. |
| Retention basis citations in `note_*` | — | D-51 deferred them. Needs counsel review before RECOSA asserts national law. |
| ~~Belgian DPA cookie guidance + 5-year figure~~ | S27 | **Resolved 18 Sept — D-98.** Primary source found and read: the "dated, versioned, previous copies retained" practice is correctly attributed to the Belgian DPA. The five-year figure is not — no primary source states it, and the comment in `database.py` already correctly called it a working figure rather than law. Nothing to change in the code; the open item was the citation, now closed. |
| ~~Leaked password protection~~ | ~~S50~~ | **Done 18 Nov (D-195)** — on, on the self-hosted Auth. Was: Supabase's security check flags it as off (9 Nov). On the hosted Supabase it is a paid-plan feature, so it stays off for now, by the user's choice. Revisit with S50: on the self-hosted Supabase (Scaleway) check whether its Auth offers the same check against known leaked passwords (HaveIBeenPwned), and turn it on before the beta. **16 Nov (D-179): S50 closed, this item stays open** — production's Auth has no HIBP setting configured. |
| Rolling retention start dates | S65 | "3 years from last contact" needs `retention_starts_from`, not a basis code. |
| ~~AI Act role: per client or per system?~~ | S56 | **Resolved 18 Sept: per system** (`systems.ai_role`), confirmed against the live schema. Per-legal-entity still waits on S51. |
| ~~Art. 4 AI literacy in the catalogue?~~ | S55 | **Resolved 18 Sept: yes**, `ai_01`, `applies_from: "2025-02-02"`. |
| ~~`applies_from` for 2 Dec 2026?~~ | — | **Resolved 18 Sept: yes**, `ai_10`. OJ-text verification against the primary source still outstanding. |
| ~~`chat.py` says Annex III applies from 2 Aug 2026~~ | — | **Fixed and verified live 18 Sept.** See D-97. |
| Art. 9(2) coverage | S65 | Both seeded paths use `employment_social_security`; the other nine untested. |
| Anthropic contracting entity | — | Ships as `dpa_status = 'unknown'` rather than an asserted default. |
| A page refresh logs the user out | S51 | Found 30 Sept. The login lives only in `st.session_state`, which a browser refresh (or opening a URL directly) replaces with a fresh, empty session. `init_auth`'s comment claims the session "survives page refreshes"; it does not. Session hardening is S51's scope (was S40); a fix needs the refresh token to survive the reload somewhere (e.g. a secure cookie). |
| Ask CCB for full-text access | — | **Idea, logged 27 Sept; premature until RECOSA is up and running.** CCB articles are bot-blocked, so CCB items reach the KB as title/teaser only (D-109). Ask CCB for a full-text feed or an allow-listed monitor, framed as a compliance service quoting them with attribution. |
| `DISPLAY_TZ_NAME` | — | Brussels for everyone. Becomes per-client on the first non-Belgian client. |
| ~~Hosting before beta~~ | — | **Resolved: D-66 to D-69. Now S50 (was S39; D-114, D-115).** |
| Marketing copy correction | — | **D-66. This week, independent of any sprint.** Framer site. |
| PDF/ODT fallback | S51 | `convert_docx_to_pdf` raises when `soffice` is missing; generation should degrade to DOCX rather than fail. |
| ~~Pinning the remaining `requirements.txt` packages~~ | — | **Done 18 Sept.** `openpyxl==3.1.5`, `pandas==3.0.6`. Verified locally only — see the file's own header note. |
| `registered_address` Annex I rendering | — | Carried from S26A. Still needs an actual generated DPA eyeballed, not a code check — never done. |
| Beta date | — | **22 Oct (D-114, D-115):** S45 and S48 finished; beta now waits on S49 (funnel), S50 (migration), then the S51 gate. Earlier: widened to four sprints before the S40 gate on 21 Sept, by request, not by new blockers (D-100). Three are now delivered the same day — S36 (D-101), S37 (D-102), S38 (D-103) — leaving only S39. The Belgian DPA retention claim is verified (D-98). Remaining non-sprint item: `registered_address` Annex I rendering, still needs an actual document eyeballed. |

### The hosting question — resolved 8 Sept 2026

See D-66 to D-69 in section 4. Summary: move to European infrastructure before
beta, self-host Supabase rather than replace it, rework the UI in Streamlit
rather than rewrite the front end, and correct the marketing copy this week
regardless.

**Resolved since the last revision:** language scope (FR/EN now, NL as S59, with
templates authored language-parallel so NL is translation not re-derivation);
`selected_client` language key (`pages/inventory.py` reads `document_languages`,
and S26C derives `doc_langs` from it).

### D-173 — GTM: three kinds of user, S64 closed, S72/S73 split off, 13 Nov

By the user, moving to customer acquisition.

- **Three kinds of user, kept distinct in how they're handled, not in the
  schema (there is no "beta" account status — see below):**
  - **Beta testers** (target: 2–3, currently 0). Free access in exchange
    for feedback and tolerating bugs. Found and invited personally — "no
    privileged contact with us" (classical marketing) does not apply; we
    are open and transparent with them about the product's state.
  - **Prospects.** The public "Free Trial" and "Free audit" paths on the
    website — ordinary marketing, no personal contact.
  - **Clients.** Paying, after a trial or not. Billing is still manual
    (S46 not built): `active` is set by hand in the back office.
  - A beta tester is **not** given the 14-day trial clock — a countdown is
    the wrong frame for someone doing us a favour. They're granted access
    directly: `pages_admin/companies.py` → Change plan or status → `active`,
    whatever plan fits, with a note. No new status or UI needed; the back
    office already does this (D-151/D-152).
- **S64 closed**, its remainder split into **S72**; **S73** opened (not
  locked) to eventually leave Framer, for price (per-locale add-on) and
  control (Compliance Pulse's display rules live in Framer's own CMS/page
  config, duplicating what the self-hosted `compliance-pulse` function
  already owns cleanly). Both roadmap rows above.
- **The trial → paid flow needs no payment page.** Sign-up never touches
  billing today (`subscribe_view.py`: "no card needed"); a trial that ends
  unconverted becomes a support ticket an admin resolves by hand
  (`database.ACCOUNT_STATUSES`, `change_account`). That is the real,
  working MVP flow, not a placeholder — a fake payment screen would be
  friction with nothing behind it. Confirmed end to end in code, not yet
  re-tested against the new Scaleway production environment (D-172).
- **The website's waitlist page is for prospects, not beta testers**, now
  that beta access is personal/manual. Its "Free Trial" buttons should
  point at the real sign-up (`https://app.recosa.eu/?signup=starter`
  etc.), not `/waitlist` — a live gap found on the public site 13 Nov,
  fix tracked outside the sprint log.


### D-174 — Compliance Pulse moves to production; two real bugs found doing it, 13 Nov

By the user, checking the back office's Monitoring page: regulatory data
there, marketing empty, and asking why — then "let's do everything and
I'll change the endpoint when everything is done."

- **The live `recosa.eu/compliance-pulse` page was still fed from dev.**
  Production's copy of the `compliance-pulse` function existed but nothing
  public read from it — the Framer site's AnySync source was never
  repointed (S50 runbook step C5). Production's regulatory monitor had
  been running daily since 12 Nov regardless, duplicating dev's work for
  a database nobody read.
- **`mistral-large-latest` now reasons before answering**, and the fixed
  `max_tokens` budgets at every call site assumed a plain-string reply.
  Two distinct failures, found on production and true of dev too:
  - `response["content"]` can come back as a list of blocks, not a
    string — crashed with `'list' object has no attribute 'strip'`,
    caught by a per-item `except`, never surfaced as an error. Silently
    dropped every CCB Advisories item, every run. One shared helper
    (`mistral_text.message_text`) now reads either shape; all 13 call
    sites across the app use it (chat, document generation, gap
    assessment, both monitors, the admin's Markdown/LinkedIn tools, draft
    inserts) — `translate.py`'s `mistral-small-latest` is unaffected.
  - Even once read correctly, the reply was often empty: the model was
    spending its whole token budget on hidden "thinking" blocks and never
    reaching the actual answer (`finish_reason: "length"`). Fixed at the
    same 10 sites with `"reasoning_effort": "low"` and a bigger budget
    (confirmed live against the actual failing items).
- **Schema drift:** production's `regulatory_updates` was missing
  `url_check_reason`, added to dev after the 12 Nov reference-data copy —
  every URL-flagged item failed to save (`PGRST204`). Added on production;
  `marketing_updates` already had it. `migration_url_check_reason.sql`.
- **Marketing monitoring moved to production**, alongside regulatory: the
  crontab runs both in sequence, `monitor_marketing.py` tested live and
  confirmed writing to production's database. Dev's `regulatory_monitoring.yml`
  lost its schedule (kept as `workflow_dispatch` only) — one pipeline, not two.
- **Buffer key copied to production**, same day: the user pasted it into
  the dev `.env` (it otherwise lives only in the admin app's Streamlit
  Cloud secrets), copied across, confirmed live — production reaches
  Buffer and sees both channels (`creagent`, `recosa-ai`).
- **History imported, 20 approved marketing articles.** Found before the
  endpoint moved: dev had 17 published + 3 approved-not-yet-published
  articles, 3 of them with their own `/pulse/{slug}` page, one with a live
  LinkedIn comment linking to it ("Europe employs more people in
  compliance than in R&D"). Copying only reference data on 12 Nov (D-172)
  was right for customer-facing tables, wrong for this one — these are
  published, externally-linked RECOSA content, not test noise. `\copy`
  from dev to production by id, excluding the generated `url_hash`
  column (the one snag — Postgres doesn't let a plain `COPY` write a
  generated column; excluding it from both the export and import column
  lists let production recompute it itself). Confirmed by calling the
  live function directly for that slug: full article back, same id.
- **The admin's status filter hid both discoveries today** — first a
  url_flagged item, then these 20 newly-imported approved ones, while the
  default filter sat on "pending" or "all"-but-stale. Generalised the
  fix from earlier the same day: both tabs now say what every other
  status holds, not just url_flagged.
- **Endpoint flipped, confirmed live.** The user repointed Framer's
  AnySync source; the public page now serves from production — checked
  directly: an item production's own monitor found today sits at the
  top, something dev's copy never had. D-174 closed.


### D-175 — Umami on the login page and the free check, not just recosa.eu, 13 Nov

By the user: can a visitor be followed from the homepage to whichever CTA
they choose, and should Umami move off its Cloud plan later (so it can
also serve Evidara).

- **`st.html()` strips a `<script>` tag before it reaches the DOM** —
  confirmed live, the element wasn't just inert, it was absent entirely.
  Fixed properly: the Docker image patches Streamlit's own static
  `index.html` at build time (`deploy/Dockerfile`), once, for all three
  apps — they share the image, so this was the only way to do it without
  a second image.
- **Same Umami Cloud property as recosa.eu** (website id
  `de0d5db7-…`), scoped with `data-domains` — Umami's own hostname
  allowlist — to `recosa.eu, www.recosa.eu, app.recosa.eu,
  check.recosa.eu`. `admin.recosa.eu` is deliberately left off: the
  script still loads there (same image) but checked live that it never
  calls the tracking endpoint, exactly as Umami's docs describe.
- **No cookies, by Umami's own design** — confirmed in its docs. This
  does not stitch one visitor's identity across the three; it only means
  all three are tracked. What actually answers "which CTA did they use"
  is the query string, tracked on every pageview by default, and the
  app's own links already carry it (`&src=`, `?check=`, `?signup=`) —
  nothing new needed there, D-174's and earlier work already did it.
  Real identity-stitching exists (`umami.identify()` / `data-distinct-id`)
  but takes real engineering to wire up; not done, not needed yet.
  Named click events (`data-umami-event`) on the Framer site's CTAs are a
  separate, smaller addition, left to the user's own Framer edits.
  **Open, flagged rather than decided:** `app.recosa.eu` is tracked
  whole — the authenticated product, not only the login/signup screen,
  since Streamlit serves one static page regardless of auth state and
  Umami can't tell the difference from here. Narrower scoping is
  possible but needs real engineering; left for the user to decide.
- **Self-hosting, for later, agreed direction:** same reasoning as S73 —
  price and control, and a shared instance would cover Evidara too
  without a second subscription. Scaleway has the headroom; not started.

### D-177 — Production's scheduled jobs had never run; crontab fixed, 16 Nov

By the user: "Regulatory keeps on running with no results", and what
runs the monitoring now.

- **Every `$RUN` job in `/etc/cron.d/recosa` was a no-op since it was
  enabled on 12 Nov.** `RUN=cd /opt/recosa/app/deploy && docker compose
  run --rm -T jobs` expands to plain words — the `&&` is not an operator
  after expansion — so `$RUN python monitor.py` ran `cd` with stray
  arguments, which dash ignores, exiting 0. Cron fired on time every day
  (syslog), every log under `/var/log/recosa/` stayed 0 bytes, and
  `monitor_runs` held only the 13 Nov hand-runs. Affected: both monitors,
  audits, the free-check delivery, incident reminders, training
  reminders. Only the backup (no `$RUN`) ran.
- **Fixed:** each line spells the command out; installed on production
  16 Nov (old file at `/root/recosa.cron.bak-20261116`).
- **The "running" run seen in the back office** was a manual one started
  at 09:43 — slow (Mistral 60 s timeouts, EDPB 503), not stuck; totals
  are only written when a run ends.
- **Server checkout reconciled with `main`, same day.** It sat on
  `e37f229` (11 Nov) with 18 files edited by hand and 6 untracked. Every
  edit was already in `main`, differing only by CRLF (copied from
  Windows); three loose root files (`chat.py`, `monitoring.py`,
  `quiz_app.py`) were older misplaced copies. Reset to `main`; worktree
  saved first to `/root/app-worktree-20261116.tgz`, strays to
  `/root/stray-20261116/`. The running image already matched `main`
  (0 files differ ignoring line endings), so no rebuild was needed.
- **How code reaches the server — now GitHub, same day.** Its `origin`
  had been `/root/recosa.bundle`: the deploy key from runbook B2
  (`/root/.ssh/github_deploy`, "recosa-prod") was made on 12 Nov but
  never added to GitHub. The user added it (read-only) on 16 Nov;
  `origin` is now `git@github.com:tligt/complai.git` with
  `core.sshCommand` pointing at that key, fetch confirmed. To deploy:
  push to `main`, then `sudo bash /opt/recosa/app/deploy/update.sh` on
  the server. Copying files by hand is what caused the drift; don't.
- `deploy/backup.sh` (called directly by cron) was executable only on the
  server, not in git — a reset would have broken the nightly backup.
  Fixed in git (`436c55a`).

### D-178 — LinkedIn drafts: Standard (Medium) or Thorough (Large), per post, 16 Nov

By the user: a LinkedIn draft failed on a 45 s read timeout, and the
regulatory run took 15½ min. Both are `mistral-large-latest` reasoning
before it answers (D-174), which `reasoning_effort` can't switch off
("low" is its minimum). Measured from production, same short post:
Large 32-100 s (669 of 828 tokens spent reasoning), Medium 2 s.

- **LinkedIn drafts:** a Standard / Thorough switch beside each
  "Generate LinkedIn draft" button, regulatory and marketing queues.
  Standard (default) = `mistral-medium-latest`, 45 s limit; Thorough =
  `mistral-large-latest`, reasoning "low", 180 s limit. The user's
  choice: Medium for most posts, Large for topics that deserve it.
  **🔄 Regenerate**, same day, by the user: once a draft exists, the same
  switch sits beside a Regenerate button; it replaces the draft (edits
  included) and saves it. One shared block for both queues
  (`_linkedin_draft_block`); the text area is filled through session
  state, Streamlit's supported way to change a widget's content.
- **"Format as Markdown"** moved to Medium: a mechanical reformat.
- **Monitors stay on Large** — relevance and severity judgments are
  where the stronger model counts, and nobody waits on them — but their
  Mistral limit went 60 s (regulatory) / 45 s (marketing) → 180 s: a
  CNIL item was dropped to a timeout on 16 Nov. Runs stay slow (~15 min).

### D-179 — Built sprints checked and closed: S50, S51, S60–S63, 16 Nov

By the user: "go through them and close the ones that are done." Each
sprint marked built-but-open was checked against its own open item,
using production's and dev's databases, not memory.

- **Closed:** S50 (production live since 12 Nov; the jobs fixed in
  D-177), S51 (token refresh: back-office logins in use for 4 h 05 and
  2 h 49 on one session in production — past the one-hour token, and the
  stored tokens' Fernet timestamps show them rewritten hours after login
  (only `sessions.create` and `swap_tokens` write them), so the refresh
  itself ran; the
  PDF/ODT fallback already degrades to DOCX, and LibreOffice is in the
  image), S60, S61, S62, S63 (built and checked 10 Nov, nothing listed
  open). **S51 was the beta gate: the gate's own sprint is now closed.**
- **Kept open, each with one concrete check left:**
  - S52 — no document has ever been generated with branding on (0 in
    dev and production).
  - S56 — the colleague's Inbox side: every notification so far went to
    one person.
  - S59 — a plan change saved from Companies (the real sign-up and trial
    start happened on production, 12 Nov).
- **Still open before the beta, not a sprint:** leaked-password
  protection on production's Auth (not configured).
- The "Delivered" line also lacked S57 (closed 6 Nov) and S64 (closed
  13 Nov); added.

### D-180 — Web analytics: UTM tags kept, funnel steps sent to Umami, 16 Nov

By the user: detailed web analytics — check Umami Cloud, a funnel, how to
track sources. Reviewed first, then "go ahead with step 2".

- **Umami as found (45 days):** 49 visitors, 394 page views, almost all
  "direct" (LinkedIn strips the referrer). The script was right on all
  four hosts, admin excluded by `data-domains`. But Framer's preview
  screenshots (`screenshot.framer.invalid`) count as visitors — the
  website's own tag has no `data-domains` — and there were no events,
  goals or funnels: inside the check and the app Umami saw a page load
  and nothing after it.
- **UTM tags kept.** `funnel_events.utm` (jsonb), and
  `record_funnel_event(..., p_utm)` keeps only the five utm_* keys, as
  strings cut to 80 characters (`migration_d180_funnel_utm.sql`, applied
  to dev and production). The app reads and strips them like `src`; the
  check keeps them in its address like `src`, and passes them on in its
  link into the app. `src` stays for our own buttons, UTM for links
  posted elsewhere.
- **Funnel steps to Umami, from the browser** (`analytics.py`):
  `check_landing`, `scope_completed`, `quiz_completed`, `signup`
  (where=check or app), `app_landing`, `email_confirmed`,
  `trial_started` — the same names as `funnel_events`. A components-v2
  element calls `umami.track()` in the visitor's browser, so Umami ties
  the events to the same visitor (a server-side call would not). Each
  event has an id the browser remembers (sessionStorage): never sent
  twice. Content-free: the step, the check, `src`, the plan — never an
  email or an answer.
- **Tested live on production** with `src`/`utm_*` = `claude_test`:
  `check_landing` and `app_landing` stored with their UTM tags and
  received by Umami with their data; the test rows removed afterwards
  (two Umami test events remain, `src=claude_test`).
- **Heatmaps: not turned on** — Umami Cloud's Business plan; the account
  is on the free plan. Funnels, Goals, UTM, Attribution and Journeys are
  available on it.
- **Website clicks, same day.** Framer AI could not write custom
  attributes (its API rejects `data-umami-event`), so one snippet at the
  end of `<body>` names each click by where the link goes:
  `cta_free_check`, `cta_signup` (+ `plan`), `cta_login`, `cta_pricing`,
  `cta_waitlist`, `cta_contact`, `cta_pulse`, and `waitlist_submit` /
  `contact_submit` on form send — with `location` (the link's `src`, else
  nav/footer/the Framer section's name) and `page`. Outbound clicks wait
  up to 400 ms for the event. Reference copy:
  `deploy/framer/umami_events_snippet.html`. The user added
  `data-domains="recosa.eu,www.recosa.eu"` to the Umami snippet (Framer
  previews no longer count). Checked live: one Umami tag per page;
  `cta_pricing` and `cta_signup` (plan=professional) received, then the
  app's `app_landing` in the same visit.
- **Found, not changed: the website's cookie banner** (Framer snippet
  `IRnS5njcr`). It asks consent for "analytics cookies", but Umami sets
  none and runs whatever the choice, so "Essential only" changes nothing;
  and it logs consents to the *dev* Supabase project with a placeholder
  key — every log fails silently. For the user to decide.
- **Next:** the Funnel and Goals reports in Umami, once events have come in.

### D-181 — S49 fully closed: the copy review is done, 18 Nov

The user reviewed the copy of the public free checks: the NIS2, AI Act and
GDPR Quick Checks (questions, answers, bands), the NIS2 scope rules, and the
result pages. Its other open item was already met: the website report email
was sent for real in the 4 Nov sign-up (D-138), recorded under S55 at the
time. **S49 closed, nothing left open.**

**Marketing consent, same day, by request:** the box beside the email field
now reads "updates on GDPR, NIS2 and the AI Act" (was "NIS2 and GDPR"), and
`CONSENT_VERSION` is `2026-11-18` (was `2026-10-22`), as D-133 left it to
this review. Leads that ticked the old wording keep `2026-10-22` on their
row, so they can be told apart. Live on production with the D-184 deploy
(production deploys by `deploy/update.sh`, not on push).

### D-182 — S52 closed: a branded document from the Documents page, 18 Nov

Production, Creagent (Professional trial). The 5 Nov branding profile was
saved in dev and never reached production (only reference data was copied
on 12 Nov, D-172), so the user saved one on Company profile: logo, colour
#003366, Arial, footer line "CREAGENT SRL". A Privacy Policy (EN) was then
generated from the Documents page at 12:01 and its DOCX and PDF read back:

- **Logo** in the page header (`header1.xml`, one image); one image in the PDF.
- **Font** Arial in the DOCX; Liberation Sans in the PDF — LibreOffice's
  metric-compatible stand-in for Arial on the server.
- **Footer** "CREAGENT SRL · 18 November 2026 · <review disclaimer>", and no
  "RECOSA" anywhere in the text. It is the closing paragraph of the body,
  not a Word page footer — the same place as the unbranded footer
  (`build_docx`).
- **Colour** #003366 in the headings — the colour saved, but that is also the
  house navy, so this run cannot tell the branded colour from the default.
  The colour path itself was checked on 5 Nov (D-144, including the
  readability darkening).

**S52 closed.**

### D-183 — S59 closed: a plan change from Companies, 18 Nov

Production back office (admin.recosa.eu), Companies, creagent.be (Professional,
trial until 26 Nov). By the ⋮ menu, *Change plan or status*:

- **12:12 — Professional → Starter**, status Trial, note "S59 test: plan change
  from Companies (switched back right after)". Saved: a new period in History
  (from 18 Nov 12:12, Starter, Trial, the note, by the admin) and the previous
  Professional period closed at the same minute. **The client app followed**:
  Company profile's *Document branding* became the Starter upgrade prompt.
- **12:14 — Starter → Professional**, note "S59 test done: back to Professional
  trial". The app shows the branding form again, with the saved branding.

History now reads four rows: account opened, trial started, Starter, back to
Professional. **S59 closed.**

**Found: the trial end is shown a day late.** The form saves the chosen day as
23:59 **UTC** (`pages_admin/companies.py`, `subscription_form`), while the
tables show dates in Europe/Brussels (`table_view._TZ`): 26 Nov 23:59 UTC is
27 Nov 00:59 in Brussels. So after a save the Companies table and History say
27 Nov, the account header says 26 Nov, and the app's countdown went from 8 to
9 days left. Saving even with the date untouched moves it: Creagent's trial
end is now 26 Nov 23:59 UTC (was 26 Nov 11:23 UTC, the sign-up time + 14
days). Fix: save the end of the chosen day in Europe/Brussels. **Fixed the
same day, D-184.**

### D-184 — Back office: a trial ends at 23:59 in Brussels, 18 Nov

The fix for the bug found in D-183. `pages_admin/companies.py` now saves the
chosen day as 23:59 **Europe/Brussels** (stored in UTC as before: 22:59 in
winter, 21:59 in summer), and reads days in Brussels time everywhere it
shows or pre-fills one — the account header ("Trial until …") and the form's
default date — like the tables already did (`table_view._TZ`). Both the
*Change plan or status* and *Extend the trial* dialogs use this form.
Checked: a saved day reads back as the same day in winter, in summer and on
the day the clocks change (28 Mar 2027).

Values saved before the fix (23:59 UTC) now read as the next day everywhere,
consistently. The one affected is Creagent's (26 Nov 23:59 UTC → shown as
27 Nov); re-saving it with 26/11 puts it right.

**Deployed the same day** (`deploy/update.sh`, server 1f592b2 → 6e362c4;
admin, app and quiz healthy). The deploy also carried D-181's consent
wording to the production quiz — pushing to main alone had not. Creagent's
trial end re-saved as 26/11 (note "Trial end corrected to 26 Nov
(Brussels), after the D-184 fix"): the account header, the Companies table
and History all read 26 Nov; the app says "9 days left" (18–26 Nov,
counting today).

### D-185 — S74 registered: yearly plans, 18 Nov

New sprint by request: **yearly tariff plans, to push customers to commit
for a year.** Registered as S74 (after S73, the last number in use), in
the After beta table; not scoped and not placed in the order.

What already exists to build on, noted so the scope starts from it:
- **Section 6 (Commercial model)**, the original pricing design: annual at
  ~15–17% off, framed as "2 months free" (~€490 Starter, ~€1,490
  Professional a year), upgrade monthly→annual any time with proration,
  downgrade only at period end. Superseded as live pricing on 13 Nov
  (D-174) but kept as the design.
- **S59's accounts and account periods**: a yearly term is a dated period
  on the account; a future-dated change (a downgrade at the end of a paid
  year) was left to S46 there.
- **S46** (Stripe, credits) has "annual" in its title. Whether yearly
  billing stays in S46 or moves to S74 is to decide when either is scoped.

### D-186 — S65 built: consistency checks on the processing register, 18 Nov

Built from the scope in 3b (written as S60), whose dependencies were met:
S26C's structured retention and S29's task register. Advisory throughout —
nothing blocks a save or a record, nothing touches a score.

**`ropa_checks.py`** — pure rules (no Streamlit, no Supabase, like
`tasks.py`), one activity at a time, each finding with a severity, a message
and the fields concerned. Only rules `readiness()` does not already block on,
so nothing is reported twice under two severities:

| Rule | Severity |
|---|---|
| Art. 9(2) condition recorded, no special category | warning |
| Consent as the basis for employees or job applicants (Art. 7(4)) | warning |
| Retention still free text (D-48: never backfilled) | info |
| Retention indefinite (Art. 5(1)(e)) | warning |
| A retention period with no reason | warning |
| An archive period with no reason | error |
| A statutory reason from another country's law (reference_values `jurisdiction` vs the client's country) | warning |
| A vendor acting as processor / sub-processor for the activity with no signed DPA (Art. 28(3)) | warning |

**Where it shows.** RoPA page: a folded "Consistency checks — n point(s)"
summary below the blocking list; the open activity shows its own findings
above its form. Action plan: a new task-register producer, `consistency`
(`tasks.consistency_findings`), keyed `consistency:activity:<id>:<rule>`,
never blocking, routed to the GDPR area (`work_items.area_of_task`).
`inventory_store.consistency()` loads the vocabulary for it. 19 interface
strings in French and Dutch (drafts).

**Fixed on the way: `readiness()` and structured retention.** It read only
the legacy `retention_period` sentence, while the activity form writes the
period as `retention_value` + `retention_unit` and leaves the sentence empty
— so a new activity with a properly set period would have been blocked as
"no retention period". It now accepts either (`RC.has_structured_retention`).

**Left out:** the scope's rule on a statutory period "set by hand" has no
field to read in today's schema; and a check on the retention reason
"Other — describe below" (`requires_text`) would fire with nothing the
client could do: the activity form has no field for that description. A
form gap, for whoever next touches the retention fields.

**Tested:** `test_ropa_checks.py` (26 checks: a clean activity says nothing,
readiness()'s rules are not repeated, keys survive a rename, worst first);
every other test script passes. Against dev's real data: the Belgian test
company's six activities with free-text retention get one info finding
each, Payroll (fully structured, Belgian statutory reason) gets none,
nothing blocks. **Not checked in the app** (the user chose to skip it).

**Deployed the same day** (`deploy/update.sh`, server 6e362c4 → 640cf2d;
admin, app and quiz healthy, no errors in the app log). The pages were not
looked at on production either (skipped by the user): the first real view
of the RoPA summary, the activity findings and the new action-plan tasks is
still to come.

### D-187 — S66 built: the Cookie Policy lists each vendor once per purpose, 18 Nov

Built from the scope in 3b (written as S61). A vendor that sets cookies for
several purposes (Google: analytics, advertising…) was one row with one
free-text purpose; ePrivacy Art. 5(3) asks for information per purpose and
consent must be specific (GDPR Art. 4(11)).

**Schema** (`migration_s66_cookie_purposes.sql`, applied to dev):
- `system_cookie_purposes`: one row per system and purpose — `purpose_code`,
  `description_i18n` (per document language), `cookie_names` (free text,
  e.g. "_ga, _gid"), `sort_order`; unique per system and purpose; deleted
  with its system; the same four RLS policies as `systems`.
- A new `cookie_purpose` vocabulary (EN/FR/NL/DE): strictly necessary,
  preferences, analytics, advertising, personalisation, social media,
  security, other — with `consent_required` (false only for strictly
  necessary; recorded, not used yet). `reference_values_type_valid` is
  extended from whatever list the database has, not retyped.

**Two changes from the written scope, on purpose:**
- **Not the `system_category` vocabulary.** It says what kind of tool a
  system is (HR and payroll, hosting) and has neither "strictly necessary" —
  the one purpose exempt from consent — nor "advertising".
- **No copy of `systems.purpose` as a first row.** "What you use it for"
  describes the tool for every document, not only this one; a copy would
  drift from it on the first edit. Instead a cookie-setting system with no
  purposes recorded renders exactly as before, from that field.

**Input.** The scope's open question (the Systems tab was a grid with no
room for a list) was settled by the 9 Nov shared table: a system opens in a
form. Under it, for a saved system that sets cookies, "What its cookies are
for": an editable table — purpose, a description per document language,
cookies — with its own Save. `clean_cookie_purposes` drops the blank last
line, refuses a duplicate or unknown purpose, and refuses a line with text
but no purpose rather than losing what was typed. Saving upserts on
(system, purpose) and deletes what was removed, so an edited row keeps its
id; it goes on the audit trail.

**Rendering** (`template_store.build_vendor_rows`, pure, split out of
`_load_vendor_rows`): one row per purpose — the description in the
document's language, then English, then the purpose's own label (never a
blank cell), cookie names in brackets, the purpose as the category, the
vendor's roles on each row. The renderer is unchanged. A failed read of the
new table gives the pre-S66 policy, not an error — so code reaching
production before the migration breaks nothing.

**Tested:** `test_cookie_purposes.py` (22 checks: no purposes = the old row
exactly, one row per purpose, language fallback, the label when no
description, editor rows cleaned and refused); every other test script
passes. On dev, a round trip on the test company's Google Analytics: two
purposes saved → two policy rows; one removed → the other keeps its row id;
cleared → the policy as before; test rows removed. **Not checked in the
app** (the form).

**Deployed the same day.** The migration first, on production's database
(`docker exec -i supabase-db psql -v ON_ERROR_STOP=1 -1`, one transaction):
8 purposes, 4 policies, RLS on; then `NOTIFY pgrst, 'reload schema'` so the
API sees the new table; then `deploy/update.sh` (640cf2d → 52202a7; admin,
app and quiz healthy, no errors in the app log). Not checked: that the API
serves the table — reading the service key on the server for a test call
was refused, rightly — and the form and a generated Cookie Policy on
production. If the API's cache had not reloaded, the policy would fall back
to the pre-S66 rows and the log would show "Cookie purposes not read".

**Not done:** catalogue entries do not pre-fill purposes (Google Analytics
could arrive with "analytics" ticked); the Cookie Policy's own text does not
yet say which purposes need consent (`consent_required` is there for it).

### D-188 — S67 built: the compliance heartbeat, 18 Nov

Built from the scope in 3b (written as S62): checks for what becomes true by
time passing, run every night, not only when somebody opens a page.

**`heartbeat.py`** — pure rules (no Streamlit, no Supabase), keys
`heartbeat:<rule>:<id>`:

| Rule | Severity | Goes to |
|---|---|---|
| Legal hold set over 30 days ago, or of unknown age — asked as a question ("is it still necessary?"), never an instruction | open | Compliance record |
| A superseded version, not on hold, reaching `retain_until` within 30 days | due, with the date | Compliance record |
| A version in force for over a year (adopted, else effective, date) — re-adopting is the review | open | Documents |
| A system added over 14 days ago and tied to no processing activity | open | Inventory |

Not repeated, because a producer already reports them: drafts never adopted,
training due, consistency findings (S65), unreviewed translations.

**Found on the way — a dead check removed.** `tasks.documents_outstanding`
warned about superseded versions nearing deletion, but it is fed the
register status view (drafts and in force only), and `retain_until` is set on
superseded versions: it could never fire. The rule now lives in the
heartbeat, which reads every version (`database.get_document_versions`);
the dead branch is gone so the two can never report the same thing twice.

**Where it shows.** The action plan computes the same findings on every
read (`obligation_view._heartbeat`), so page and job cannot disagree. Routed
to the Documents area, a system finding to GDPR (`work_items.area_of_task`).

**`monitor_heartbeat.py`** — nightly (crontab line added: 03:40 UTC), every
company: records what opened and closed in `task_events` (actor
"heartbeat"), and emails the owner one content-free message — "Something in
your compliance record needs a look", a link to the action plan, nothing
about the company (D-05) — when something opened that night and the last
email was a week or more ago, or as a reminder after 30 days when findings
stay open (`clients.heartbeat_notified_at`, `migration_s67_heartbeat.sql`).
`--dry-run` writes and sends nothing.

**The guard that matters.** `obligation_store.reconcile` closes every open
task missing from the findings it is given. A job that computes one
producer and passes the whole history would close every other task on
every company's action plan. The job reconciles only the heartbeat's own
history (`heartbeat.scoped`); a test proves both the danger and the guard.

**Nothing acts:** no hold released, nothing deleted or adopted.

**Tested:** `test_heartbeat.py` (holds, retention, review, systems, stable
keys, the reconcile guard, the email rule); every other test script passes.
Dry run on dev: 5 companies, one finding — "one.com", added 30 Sep, tied to
no activity, genuine; would email the owner. Nothing else is due on dev (no
holds, earliest deletion date 2031, nothing in force for a year yet), which
is the right answer, so those rules are proven by tests only.

**Not built:** the website-drift crawl (the live policy against the version
in force) — the largest single check, left for its own piece of work.

**Deployed the same day.** The migration on production's database (one
transaction, then the API schema reloaded); `deploy/update.sh` (52202a7 →
9aa1f88; admin, app and quiz healthy); `deploy/crontab` installed to
`/etc/cron.d/recosa` (the previous file kept as
`/root/recosa.cron.bak-20261118`; the two now match). A dry run through the
jobs container, as cron will run it: 1 company (Creagent), no findings, no
errors. **The first real run is 19 Nov, 03:40 UTC**; its log is
`/var/log/recosa/monitor_heartbeat.log`. Not yet seen: a real email.

### D-189 — S71 built: CRA Art. 14 reporting on the incident clock, 18 Nov

Built from `scope/s71_cra_reporting_scope.md` (D-158) "now, as good a time as
any" — not urgent: no client is known to make products with digital
elements yet.

**The law, checked first.** The scope's Art. 14 table came from ENISA's pages
because EUR-Lex did not load on 10 Nov; it did not load for an automated
fetch today either, so it was read in the browser pane from the OJ text
(Reg. (EU) 2024/2847). It holds: early warning 24 h (Member States; for an
incident, whether unlawful or malicious acts are suspected); notification
72 h; intermediate report when the CSIRT asks (14(6)); final report "no
later than 14 days after a corrective or mitigating measure is available"
(vulnerability) or "within one month after the submission of the incident
notification" (incident); to the coordinator CSIRT of the main establishment
via the SRP, ENISA at the same time (14(7)); users informed "in a timely
manner" (14(8)). Art. 14 applies from 11 Sept 2026 (Art. 71(2)).

**The open questions, settled:**
1. *Any client a manufacturer?* None known — built anyway, by request.
2. *Coordinator CSIRT per country* — not asserted. `authorities()["cra"]`
   reads `cra_csirt_*` from the jurisdiction metadata when someone has
   checked a country (with `cra_csirt_verified_on`); until then it shows the
   NIS2 CSIRT, **marked unverified**, with the instruction to confirm the
   coordinator on the SRP. No jurisdiction data was changed.
3. *NIS2 overlap* — two separate tracks; one incident can run both clocks.
4. *A `cra_01` obligation* — not added: it changes scoring and the register,
   and belongs to the full CRA sprint (Dec 2027 obligations).
5. *Before S60?* — moot; S60 closed 16 Nov.

**Schema** (`migration_s71_cra_reporting.sql`, applied to dev):
`clients.cra_manufacturer` (NULL = not answered) and `cra_scope_note`;
`incidents.cra_type` (vulnerability / severe_incident / none, CHECKed),
`cra_product`, `cra_member_states`, `cra_fix_available_at`,
`cra_intermediate_due`.

**Rules** (`incident_rules.py`): five kinds — early warning, notification,
intermediate, final, users — on the existing clock, from the moment of
awareness. `cra_applies`: the company's answer, else "CRA" in its
regulations; **unlike NIS2, an unanswered question does not open the clock**
(three "to decide" deadlines on every SME's every incident would teach people
to ignore the column). Not assessed → to decide; "neither" → not required.
The final report is undated until it can be: 14 days after the recorded fix,
or one month after the notification was sent. A "significant" team contact
is alerted, and its contract clock runs, for a CRA-reportable incident too.
Reminders, the action plan, Home and the incident file follow unchanged
(the file gains the CRA assessment rows).

**Drafts**: the four reports always in **English** — the SRP takes no other —
listing Art. 14(2)/(4)'s items in order, unknowns left `[to complete]`, no
LLM (D-117); follow-ups headed in English too. The users' notice in the
language picked, with a pointer to a machine-readable advisory (CSAF).

**Pages.** Obligations: a folded "CRA — do you make products with digital
elements?" for every company, with the reason. Incidents: a "Product
security (CRA)" block in the assessment; in Notify, the recipient, the SRP
link, the note on EU Login/MFA and the portal's early 72-h counter, and the
English-only notice; in Follow up, "a fix is available" (dates the final
report) and "the CSIRT asked for an intermediate report". Closing does not
wait for the CRA final report, as for NIS2's. 28 interface strings in
French and Dutch (drafts).

**Tested:** `test_cra_reporting.py` (manufacturer or not, unassessed, each
type, each final-report date, the intermediate request, NIS2 and GDPR clocks
unchanged by the new track, alerts and contract clocks, the authority
fallback, English drafts, the users' notice, action-plan tasks) — the first
tests of `incident_rules.py` at all; every other test script passes.
**Not checked in the app.**

**Deployed the same day.** The migration on production's database (one
transaction; all seven columns present), the API schema reloaded, then
`deploy/update.sh` (9aa1f88 → 867c776; admin, app and quiz healthy, no
errors in the app log). The hourly reminder job run once on the new code:
0 open incidents, 0 emails, 0 errors — it loads and runs; the CRA branches
themselves are proven by tests only, since production has no incident.

### D-190 — S72: the Netherlands and Luxembourg get their own country data; the Dutch DPA is built, 18 Nov

By request ("finalize S72"), in the order agreed: the country data and the
Dutch SCC here, the lawyer's review split off (now **S75**) because only a
lawyer can do it.

**1. NL and LU country data** (`migration_s72_jurisdictions_nl_lu.sql`,
applied to dev). Until now only BE and FR had a jurisdiction row: a Dutch or
Luxembourg company got "[to complete]" for its authority and channels and the
generic cookie text. Everything below was read on the authority's own site on
18 Nov; the pages are listed in each row's `links_note`. Nothing borrowed
from Belgium (S64's rule).

| | Netherlands | Luxembourg |
|---|---|---|
| GDPR authority | Autoriteit Persoonsgegevens (AP) | CNPD |
| Breach channel | Meldformulier datalekken only — not phone, post or email; Dutch, 30–60 min, a session can be saved | No portal: the CNPD's Word form, emailed as .docx to databreach@cnpd.lu (GPG key offered) |
| NIS2 law | Cyberbeveiligingswet, in force 15 Aug 2026 | Loi du 5 mai 2026 |
| NIS2 channel | Central reporting point on MijnNCSC: one report reaches the sector CSIRT and the supervisor | ILR's SERIMA platform, for the sectors the ILR supervises (others: their own authority) |
| ePrivacy law | Telecommunicatiewet art. 11.7a | Loi modifiée du 30 mai 2005, art. 4(3)(e) |
| Reject as easy as accept | Yes (AP rule of thumb 2) | Yes, **advisory** ("recommande fortement") |
| Cookie walls | Not allowed (AP) | No valid consent (CNPD) |
| Consent renewal | — | 12 months, **advisory** |
| Numeric cookie limits | None published | None published |

Checked through the real code: `incident_rules.authorities()` gives each
country's own authority, channel and note in NL, FR and EN, marked verified;
`resolve_jurisdictions` reads the cookie rules, and a company in all four
markets still takes the strictest of each (FR's 13 and 6 months).

**2. The Dutch DPA — built, waiting on one file.** The DPA is the 14th
Dutch template S64 could not translate: its clauses must be the official
Dutch text of Decision 2021/915, mechanically patched (D-42), never
retyped. The pipeline now does Dutch:
- `extract_oj_pdf.py`: the Dutch running header, the "BĲLAGE" ligature, and
  the Dutch headings (AFDELING / Bepaling / BIJLAGE).
- `template_seed_dpa_patch.py`: Dutch anchors, read from the Dutch OJ text in
  the browser — note that the Dutch OJ prints the time-period blank in
  English, "[SPECIFY TIME PERIOD]"; per-language heading words in `verify()`;
  a Dutch fixture; RECOSA's Dutch cover and annexes (I–IV, Aanhangsel 1),
  with the draft banner. EN and FR outputs proven byte-identical to the
  committed files; the self-test passes for all three languages.
- `load_template_nl.py` loads `templates/dpa_scc_nl.md` as the Dutch DPA.

**What stops it here:** the raw Dutch text. EUR-Lex refuses automated
fetches, and fetching it while posing as a browser was rightly refused; the
documented route is the OJ PDF saved unedited, then
`python extract_oj_pdf.py <pdf> nl`. Waiting on the user to download
CELEX_32021D0915_NL_TXT.pdf.

**3. The lawyer's review → S75** (roadmap row above).

**The Dutch DPA, finished the same day.** The user downloaded
CELEX_32021D0915_NL_TXT.pdf (kept out of git, like the EN/FR PDFs: the
committed source is the extracted raw text). Running the pipeline on it found
three things, fixed in `extract_oj_pdf.py` (layout only):
- **A real extraction bug:** a Windows build of poppler writes Latin-1 unless
  told otherwise — "Hiërarchie" came back as "Hi�rarchie", and the
  Dutch annex heading, unreadable, was never found, so the whole act
  (recitals included) was kept. Now `pdftotext -enc UTF-8`.
- **Dutch sub-points run inline** in the PDF ("…2018/1725. c) Deze…"): put on
  their own line only after a sentence end or a title, and only before a
  capital, so a cross-reference ("onder a) van") stays put.
- **The bare "BIJLAGE" heading** re-joined to its title by the unwrap.
Left as is: single-paragraph clauses 4 and 6 keep their title on the body
line — the Dutch PDF prints them on one line and nothing structural marks
where the title ends; the wording is untouched and verification counts them.

**Proof that only layout changed:** with whitespace removed, the raw Dutch
file and pdftotext's own output are identical (25,959 characters); no
hyphenation splits. The patch then resolved every option (no OPTIE marker
left, Option 1 of 7.7(a) gone, Option 2 unlabelled, the blank filled), and
`verify()` passed (10 clauses, 3 sections, 4 annexes, the expected fields,
flags and tables). EN and FR outputs remain byte-identical to the committed
files (line endings aside).

`load_template_nl.py --check dpa` passed (same structure as the English
DPA) and the Dutch DPA was loaded on dev (nl-BE/nl-NL, version 1). Rendered
for the dev test company through `generate()`, writing nothing: not blocked,
no outstanding field, no merge tag left, 10 clauses; Clause 7.7(a) reads
"ten minste 30 dagen van tevoren".

**S72 closed. Deployed the same day:** the migration on production's
database (NL and LU rows present beside BE and FR, verified 18 Nov);
`deploy/update.sh` (867c776 → a82b53e; admin, app and quiz healthy); then
`load_template_nl.py --check dpa` and `load_template_nl.py dpa` in the jobs
container, against production's own English DPA — "dpa: ok", "loaded (nl-BE,
version 1)". Production now has an in-force Dutch version of all 14 document
types. Not looked at in the app: a Dutch DPA generated on production.

### D-191 — The quick checks' teaser shows each area's verdict; only the advice is locked, 18 Nov

By the user, from a screenshot of the public GDPR Quick Check: "poor UX —
some points are compliant and some not, but we're not showing anything… a
prospect will not understand all these locks that resemble bullet points."

**The teaser was** the area names, each behind a padlock, and "2 of 10 areas
need attention" without saying which. Ten identical locks read as bullet
points, and the one thing the person had just earned was withheld.

**Now** (`funnel_ui.render_quiz_breakdown`, locked view — one component, so
the GDPR, NIS2 and AI Act checks all change):
- each area's verdict in the open: 🟠 **needs attention** (answer below 2,
  `funnel.weak_areas`'s rule) in a box first, then ✅ **in place**;
- the lock only where something is withheld: under each orange area, "🔒 What
  to do, and the document that covers it: in your full report";
- below, when anything needs attention: "**See how to fix these N areas** —
  your full report… comes free with an account";
- the results step's folded section is "Your breakdown by area", no lock.

Why it should convert better: what brings someone to sign up is not whether
an area is weak — they half know — but what to do about it. A visible "2 to
fix" is a small, concrete, personal task; ten padlocks read as a paywall.
Nothing else changes: the score, the "N of M" count, the result email (full
result after confirmation) and the in-app "Your free check" (unlocked) are as
they were. The website check's own teaser (counts only, "🔒 every finding…")
was not part of the request and is unchanged.

Checked: a preview page calling the real component with sample answers —
GDPR (2 of 10), NIS2 (2 of 13), AI Act (2 of 9) — each shows its two orange
areas boxed with the lock line, the rest ticked, and the call to action. Six
strings in French and Dutch.

**Deployed the same day** (`deploy/update.sh`, a82b53e → 16f507c; admin, app
and quiz healthy, no errors in the free-check log); check.recosa.eu loads on
the new code. Not completed there on purpose: a run-through would record real
funnel events in production's analytics — the first real prospect's result
page is the live check.

### D-192 — The quick checks' teaser: four states, nothing shown as finished, 18 Nov

By the user, trying D-191 live: "too green — answered the last or the one
before on every question but one, got one orange and the rest green. That
gives the impression they don't need us. Is it really binary? Even the best
answer is 'mainly taken care of' until we analyse it."

**Right on both counts.** D-191 coloured answer 2 green, but answer 2 reads
"documented, not regularly reviewed" (NIS2) or "partly in place" (GDPR, AI
Act) — and the register itself records it as **partial**
(`funnel._DECLARED_STATUS`). The teaser was more generous than RECOSA. And
even answer 3 is a declaration nobody has seen evidence for.

**Now** (`funnel_ui.render_quiz_breakdown`, locked view; all three checks):

| Answer | Shown |
|---|---|
| 0 | 🔴 not in place |
| 1 | 🟠 started |
| 2 | 🟡 partly in place |
| 3 | ✅ declared in place — to confirm (green, by the user's choice, always with that text) |

- Every area carries a locked line: for 0–2 what to do and the document that
  covers it; for 3, "Based on your answer. 🔒 What we would check to confirm
  it — the evidence an authority would ask to see".
- The count is "N of M need work, K declared in place": `funnel.weak_areas`
  now counts everything below 3 (it counted below 2), so it agrees with the
  register. The results step's line says "need work".
- The call to action names both: "Fix the N areas that need work, and confirm
  the K areas you declared" (or the one that applies).
- Unchanged: the score and its band — a good score still reads "Good
  foundation"; the message is "solid base, here is what is left and what we
  would verify", not alarm.

The user's case, previewed with the real component (best or second-best
answer everywhere, one lower): GDPR 24/30 "5 of 10 need work, 5 declared in
place" (was "1 of 10"); NIS2 32/39 "6 of 13 / 7"; AI Act 22/27 "4 of 9 / 5".
Eleven strings in French and Dutch.

**Deployed the same day** (`deploy/update.sh`, 16f507c → 237fa68; admin, app
and quiz healthy, no errors in the free-check log) — live on
check.recosa.eu.

### D-193 — The quick checks' teaser: one line per area, no account in the closing line, 18 Nov

By the user, after D-192: remove the text under each area ("🔒 What to do,
and the document that covers it…", "Based on your answer. 🔒 What we would
check…") — the areas and their states say enough; and the closing line's
"comes free with an account" gave the impression an account is needed, so
paid. "Let him follow the flow and he'll understand."

Now: one line per area (icon, name, state), nothing under it; the closing
line reads "Fix the N areas that need work, and confirm the K areas you
declared — your full report will detail the actions to take." (the variants
with only one kind keep their first half). The four states, the count and
the score are as D-192 left them. The six interface strings no code uses any
more were removed from the French and Dutch catalogues; the new ending added
in both. Previewed with the real component: the GDPR case fits on one screen.

**Deployed the same day** (237fa68 → d8a92eb; admin, app and quiz healthy, no
errors in the free-check log) — live on check.recosa.eu.

### D-194 — Two marketing sources: Tech Policy Press and DPOblog, 18 Nov

By request. Added on production's `monitoring_sources` (where the marketing
monitor runs, D-174), as RSS like Euractiv and Politico:
- **Tech Policy Press** — `techpolicy.press/rss/feed.xml`, category Policy.
  Mostly US policy, so filtered to EU stories: " eu ", " eu's", "europe",
  "brussels", "gdpr", "ai act", "digital services act", "digital markets
  act", "data protection", "nis2", "cyber resilience", "data act". The match
  is a lowercase substring (`monitor.parse_rss`), so "EU" is padded with
  spaces — bare "eu" matches "queue". Tested on the live feed: 3 of 20 kept,
  the three EU stories; a first version without " eu " missed two.
- **DPOblog** — `dpoblog.eu/feed`, category Regulatory, no filter (all GDPR /
  EU data protection); 10 of 10 kept.

`load_monitoring_sources(monitor_type="marketing")` in the jobs container
lists 11 active sources, both new ones included. First real run: the next
daily marketing monitor (07:00 UTC). Not added to dev, where marketing
monitoring no longer runs.

### D-195 — Leaked-password protection on, 18 Nov

By request — the last pre-beta item left from S50. A paid toggle on hosted
Supabase; built into the open-source Auth (GoTrue v2.197.0 on Scaleway, whose
binary carries the HIBP configuration and the pwnedpasswords range lookup).

- **Setting:** `GOTRUE_PASSWORD_HIBP_ENABLED: "true"` in
  `deploy/supabase.override.yml`, beside RECOSA's other Auth settings. On the
  server that file is a copy (`/opt/recosa/supabase/docker/docker-compose.override.yml`);
  it was checked identical to the repo's previous version before being
  replaced (old copy kept as `/root/supabase-override.bak-20261118`), then
  only the auth container was recreated — healthy, the variable present.
- **Privacy:** only the first 5 characters of the password's SHA-1 hash leave
  the server (k-anonymity); never the password, the full hash or the email.
  The service (Have I Been Pwned) is outside the EU, but receives nothing
  personal — worth one line in the privacy notes.
- **The app:** Auth answers `weak_password`; `auth.password_refused` maps it
  to `LEAKED_PASSWORD_MSG` ("This password has appeared in a known data
  breach…") at sign-up, on the password-reset page (without the "ask for a new
  link" advice, which would be wrong here) and on Account (FR/NL).
  Deployed (d8a92eb → 332836f).
- **Proof on production:** a sign-up for a dummy example.com address with
  "password123", from the jobs container with the app's own client →
  refused, `weak_password`; no account created (0 rows in auth.users). The
  app's mapping recognises that exact error.

Not tested: what happens when HIBP is unreachable — the setting for failing
closed was left at its default.

### D-196 — RECOSA's own privacy notice revised; its text now kept in git, 18 Nov

By request, after D-195 ("update the privacy notice"). The notice is published
on Framer at recosa.eu/privacy-policy and had no copy in the repository.
Read live on 18 Nov ("Last updated: June 2026") and revised into
`docs/legal/privacy-policy.md`, the source to paste into Framer from now on.

Beyond the leaked-password check, the published text no longer matched the
product:
- **Sub-processors:** it listed Supabase (Frankfurt), Qdrant Cloud and
  Streamlit hosting — all replaced on 12 Nov by servers RECOSA operates at
  Scaleway, Paris (D-172). Now: Scaleway, Mistral, Brevo, Umami.
- **The free checks** (answers, website checked, email, marketing consent)
  were never described; added, with their legal bases and the 24-month
  retention of unconverted leads (D-115, enforced in the database).
- **Analytics** also run on the login page and the free checks (D-175).
- **Security:** the HIBP check (D-195) and where the servers are.
- **Complaints:** the Dutch and Luxembourg authorities (D-190).
- **Cookies:** "our analytics set no cookies" — true of Umami; note that the
  website's cookie banner still asks consent for analytics cookies (the open
  reminder from 16 Nov).

Umami's location confirmed by the user the same day: Frankfurt.
**Published on Framer the same day** by the user, from the list of changes
only; checked on the live page — every change present, Supabase, Qdrant and
Streamlit gone. The repo file was aligned to the live wording ("Germany
(Frankfurt)", parentheses in the hosting sentence).

Notifying registered users of the change: not needed — there are none yet
(the user, 18 Nov). The processor change is a
material change; the notice itself promises to email registered users.

### D-197 — The website's cookie banner: remove it; the Cookie Policy rewritten to what the site does, 18 Nov

By request ("can you modify the banner?"), the open reminder of 16 Nov
(D-180's finding). Framer's custom-code snippet cannot be edited from here, so
this is the recommendation and the text, for the user to apply.

**Checked in a browser, 18 Nov:**
- **recosa.eu** sets no cookies and nothing in local storage; its analytics
  are Umami and Framer's own (events.framer.com), both cookieless; fonts come
  from Framer's CDN (no Google Fonts on the website).
- **The banner** ("By clicking Accept, you consent to our use of analytics
  cookies") changes nothing either way — no script is loaded or blocked by the
  choice — and logs the choice to the DEV Supabase project with a placeholder
  key, so every log fails. The only thing it stores on the device is its own
  answer.
- **app.recosa.eu**: `_streamlit_xsrf` (Streamlit's security cookie),
  `recosa_sid` after login (7 days at most, 24 h idle, sessions.py), the
  Streamlit theme in local storage — all strictly necessary; Umami; and
  **Google Fonts from fonts.googleapis.com** — the other half of the
  reminder, still open, and on the app, not the website.

**Recommendation: remove the banner** (the whole snippet, with its 🍪
re-open button). Nothing on the website needs consent, and a banner that
asks for consent it does not use is the kind of thing a compliance product
cannot afford to be caught with. No replacement banner: any dismissible
notice would itself store something on the device.

**Cookie Policy rewritten** — `docs/legal/cookie-policy.md`, the source for
recosa.eu/cookie-policy from now on: the website sets no cookies; the
platform's three strictly necessary items, named, with their durations; the
analytics cookieless. The published version (June 2026) described analytics
cookies with consent, a website CSRF cookie and the banner.

The privacy notice's "Cookies" section (D-196) already matches.

### D-198 — Public Sans self-hosted: the apps no longer call Google Fonts, 18 Nov

By request — the second half of the 16 Nov reminder. All three Streamlit apps
loaded Public Sans from fonts.googleapis.com, which sends each visitor's IP
address to Google (LG München, 20 Jan 2022, 3 O 17493/20). Three places:
`.streamlit/config.toml` (the theme font of all three apps), and an
`@import` in `login_page.py` and in `quiz/quiz_app.py`.

- **The files:** Public Sans v2.001, the official USWDS release (pinned tag,
  not the develop branch; SIL Open Font License — the licence is kept beside
  them): the five weights the apps use, Regular to ExtraBold, 33–34 KB of
  WOFF2 each. In `static/fonts/` for the client app and the back office, and
  a copy in `quiz/static/fonts/` — Streamlit serves `static/` next to each
  app's own main script, and the free check runs from `quiz/`.
- **The config:** `server.enableStaticServing = true`; five
  `[[theme.fontFaces]]` tables pointing at `app/static/fonts/…`;
  `font = "Public Sans, sans-serif"`. The two `@import` lines removed —
  their CSS already names 'Public Sans', which now resolves to these faces.

Checked locally in the browser: the free check, the login page, and a page
on its own path (/inventory) — every Public Sans file from
`/app/static/fonts/` (HTTP 200), **0 requests to Google**, the faces loaded
as `document.fonts` reports. The website (Framer) needed nothing: it serves
its fonts from its own CDN.

**Deployed the same day** (d8a92eb… → 6794bcc; admin, app and quiz healthy).
On production, in the browser: app.recosa.eu and check.recosa.eu contact only
themselves and Umami — **no request to Google** — and Public Sans loads from
`/app/static/fonts/` (served 200, 33,612 bytes for Regular).

### D-199 — S76 registered: company size from the NBB's filed accounts, 20 Nov

By request, after a look at what the National Bank (Central Balance Sheet
Office) offers — read on nbb.be on 20 Nov, and the Extract quick-start guide
the user downloaded:

| Channel | What | Price |
|---|---|---|
| Consult | One company at a time, on the website (filed accounts as PDF) | Free |
| NBB.Stat | Aggregated statistics only | Free |
| Extract | Selection by financial year and model type (mandatory), company numbers (≤500), postal-code range, NACE codes; exports identification, accounting data and ratios as CSV; ≤80,000 companies per request | €500/year |
| Web services | "Authentic Data" Query and Daily Extract (and archives) | Free — the paid "Improved Data" products end 1 Jan 2027 |

**For prospecting** (the user's question): Extract. No size criterion is
listed among its search criteria, but the mandatory model type is a size
class (micro / abbreviated / full) and the accounting export carries the
employee and turnover figures to filter in a spreadsheet. To confirm with the
NBB (client.ba@nbb.be) before subscribing: whether size thresholds can be
search criteria, and the column names. No contact persons in the data.

**For the product:** Authentic Data Query, free, one company per call —
registered as **S76** (roadmap row above), after the beta, not scoped.
Consult is for a person, not for the app (no API).

### D-200 — Beta invitation codes: Professional, free during the beta, 20 Nov

By request: the LinkedIn message to beta testers offers RECOSA "free during
the beta", but the link led to the usual "14-day free trial". The user wanted
a personal code that says so and makes the offer feel selective. Their
decision: **Professional, no end date** ("I won't put a date that far away"),
since a promised end date would be owed even if the venture stops.

- **Database** (`migration_d200_invitation_codes.sql`):
  - `invitation_codes` (code, plan default professional, note, max_uses
    default 1, uses, active) and `invitation_redemptions` (code, user, unique
    together). RLS on, no policies.
  - `invitation_code_valid(code)`, which anyone may call.
  - `claim_invitation_code(code, user)`, service role only. The atomic
    `uses < max_uses` update means two sign-ups can't share a one-use code;
    the same user claiming again gets the same answer.
- **`invitations.py`:**
  - codes look like `BETA-<NAME>-<4 chars>`, with no 0/O/1/I/L
  - the link opens the free check with `?code=` and the UTM tags
    linkedin / dm / beta
  - `redeem` makes the account **active** on the code's plan, with a note in
    `account_periods`. It only acts on a registered or trial account, and
    never downgrades a paying one.
- **Free check:**
  - a "You're invited" banner
  - the code carried in the sign-up metadata and applied at first login
    (app.py)
- **App sign-up:**
  - with a valid code from the link: a "You're invited" banner instead of the
    plan cards, "Create my account", no trial line, and the pitch pill reading
    "Beta invitation · free during the beta"
  - without a link code: an optional "Invitation code" field
  - an invalid code is refused before the account is created
- **Back office → Acquisition:**
  - create a code (name, note, uses)
  - copy its link
  - list codes, with who used them
  - switch a code off
- **Found while checking:** the code was first validated lazily while the
  page drew. Streamlit interrupts a fresh session's first run, and the "already
  checked" mark was set before the answer arrived, so the code was lost for the
  session. It is now checked once in app.py when the link is read, before the
  address is cleared, so an interrupted run simply reads the link again.
- **Verified on dev:**
  - end to end: registered Starter → active Professional with its period
    note; a second redeem changes nothing; a second user is refused
  - the free check and the app sign-up, with a valid and an invalid code
  - the test code was deleted
  - `test_invitations.py` and all 14 test files pass
- **Deployed the same day:** the migration was applied first (psql, then
  `NOTIFY pgrst`), then update.sh ran; admin, app and quiz are healthy.
  Checked on production with a temporary code, deleted afterwards. The
  invitation shows on check.recosa.eu (with the UTM tags kept) and on
  app.recosa.eu's sign-up page (pill and form).

### D-201 — App checks, owner alerts, the free check counted per visitor, 23 Nov

By request.

**App checks** (local, on dev, with a throwaway account holding a copy of the
demo company; account and data deleted afterwards):
- **S65 closed:** the consistency-checks panel shows 6 points across 6
  activities.
- **S66 closed:** purposes show on the system form.
- **S71 closed:** the CRA answer saves, and a vulnerability incident gets
  the four CRA deadlines.
- **S67:** runs nightly on production without errors and finds nothing, so it
  sends no email, which is correct. A real email is still to be seen.

**Owner alerts** (`owner_alerts.py`, cron every 10 minutes, to
`OWNER_ALERT_EMAIL`): one email per run listing what is new:
- a free check finished (its results page reached), with the checks done,
  where the visitor came from, and whether they signed up;
- a new account (trial or beta invitation), with the email and source;
- a paying client: an account period active on a paid plan and not opened by
  a beta invitation. Today that is set from the back office; Stripe (S46)
  will write the same period.

`owner_alerts` remembers each item, so it is announced once and a missed run
is caught up within two days. Test accounts (`signup_source` "test") are left
out. The job runs server-side, so the public free check holds no email key.

**Funnel per visitor:**
- `funnel_events.visit` holds an anonymous id per free-check visit: random,
  kept in the page's own address (`v=`), no cookie, carried over a reload.
- New event `results_viewed`.
- Acquisition → "Free check — visitors, step by step": opened → reached
  results → signed up, with the finish rate, the sign-up rate at the end, and
  the overall rate. Counted from 23 Nov; older events have no visit id.

**Fixed:** `record_funnel_event` accepted six event names, so D-200's
`invite_redeemed` was silently dropped. It now accepts it (migration
`migration_d201_owner_alerts_funnel_visits.sql`, which also replaces the
function with the one-argument-longer version).

**Verified on dev:**
- the free check's events carry the visit id, and a reload keeps it;
- an alert dry run lists one finished check (not two after a reload), and,
  with the test account briefly counted, the new account and the paying
  client;
- the Acquisition block shows 3 → 1 → 0, 33%;
- `test_owner_alerts.py` passes.

**Answered, not built:**
- **Stripe without a subscription:** Stripe has no monthly or set-up fee —
  1.5% + €0.25 per EEA card payment, plus Stripe Billing at 0.7% of billed
  volume on pay-as-you-go (no €500/month plan needed). That is about €1.33 on
  a €49 Starter month and €3.53 on a €149 Professional month. Nothing to pay
  until someone pays. Building it is S46.
- **Framer audit:** translation locales are an add-on at $20 per locale per
  month, on top of the plan. FR + NL is +$40/month. Alternative proposed:
  S73 (self-host the site; Astro with built-in i18n behind the existing
  Caddy).

**Deployed the same day:**
- the migration was applied first, then update.sh ran; admin, app and quiz
  are healthy;
- `OWNER_ALERT_EMAIL` is set in `deploy/.env` on the server (the owner's
  recosa.eu address);
- the crontab was installed by hand (`install -m 0644 deploy/crontab
  /etc/cron.d/recosa`) — update.sh does not do this; the only difference from
  the live file was the new line.

Checked end to end on production: a results page reached on check.recosa.eu
recorded `results_viewed` with its visit id, and the job sent the alert
(Brevo accepted it). The test visit was then deleted from `funnel_events`.

### D-202 — S74 yearly plans and S76 filed company size, 23 Nov

By request ("go for 74 and 76").

**S74 — yearly plans.**

Rule: each plan is sold per month or per year, and a year costs 11 months
(`pricing.py`). Starter is €49/month or €539/year; Professional is
€149/month or €1,639/year. Enterprise and Advisory stay priced with the
customer.

- `accounts.billing_cycle` and `account_periods.billing_cycle` hold
  monthly / yearly; NULL means not chosen (trials, invitations, older
  accounts). Migration `migration_s74_billing_cycle.sql`.
- `change_account(billing_cycle=)` keeps the cycle unless it is given. A
  change of cycle alone opens a period, so a yearly term counts from that
  day. `billing_since()` finds the start of the current unbroken term.
- **Subscribe page:** a Yearly · 1 month free / Monthly switch, yearly
  selected. Yearly shows "€44.92 a month, billed yearly — you save €49";
  monthly shows the yearly price as the alternative. The plan request
  ticket carries the cycle and price.
- **Sign-up plan cards:** "€49/month · €539/year".
- **Account → Plan:** for an active plan, "Billed yearly · €1,639/year excl.
  VAT · committed until 23 Nov 2027". On monthly, a line says that yearly
  saves a month.
- **Back office → Companies:** a Billing field in "Change plan or status",
  and a Billing column.
- Interface text in FR/NL; `test_pricing.py`.
- **Verified on dev:** periods written as expected, with no new period when
  nothing changes; the Account line; the subscribe page in both cycles.

The website's pricing page (Framer) still shows monthly prices only, and is
to be updated by hand.

**S76 — company size from filed accounts (Belgium).**

`nbb_accounts.py` calls the National Bank's Authentic Data service, read on
developer.cbso.nbb.be on 23 Nov:
- base URL `https://ws.cbso.nbb.be/authentic`, key in the
  `NBB-CBSO-Subscription-Key` header, plus `X-Request-Id`;
- `/legalEntity/{CBE}/references` lists the filings; the newest year wins,
  then the latest deposit, so a correction replaces the initial filing;
- `/deposit/{ref}/accountingData` with `Accept: application/x.jsonxbrl`
  gives the figures;
- rubrics read: 9087 (average FTE), else 1003 (total FTE, social balance
  sheet), and 70 (turnover).

The JSON's nesting is read loosely (any object with a code and a value, the
current period only) until the first real call confirms it. Stored in
`clients.filed_figures` (migration `migration_s76_filed_figures.sql`).

Where it shows:
- **Company profile:** a "Filed figures — National Bank of Belgium" panel
  with average FTE, turnover, year, and when filed and read. When the
  declared size band differs, a warning and "Use the filed size". With NIS2
  among the regulations, a hint: small, or medium or larger (50 staff or
  €10 M turnover; the balance-sheet test is not read).
- **New Belgian company:** read automatically on creation.
- **Nightly heartbeat:** reads again at most every 30 days.
- Everything is hidden while `NBB_CBSO_KEY` is empty.
- FR/NL; `test_nbb_accounts.py`.

Verified on dev with sample figures and a placeholder key, removed
afterwards; no call was made to the NBB. The panel, the warning, and "Use
the filed size" work: the database and the profile's Employees field both
follow.

**Found:** the profile form's Employees field kept its old value in the
session, and a later Save could have put it back. It is now keyed on the
stored size.

**To go live:**
1. The user subscribes to "NBB CBSO Web Services – Authentic Data" on
   developer.cbso.nbb.be.
2. The key goes into `deploy/.env` on the server as `NBB_CBSO_KEY`.
3. One real lookup confirms the JSON shape.

**Deployed the same day:**
- both migrations were applied first, then update.sh ran; admin, app and
  quiz are healthy, and the crontab is unchanged;
- checked on production: app.recosa.eu's sign-up cards read "€49/month ·
  €539/year";
- the heartbeat dry run is clean and skips the filed figures while there is
  no NBB key;
- no account has a billing cycle yet: it is set when a client subscribes.

Follow-up the same day: the sign-up plan cards read "€49/month" and then,
on a turquoise line of its own, "or €539/year — 1 month free" (86c9bcd,
deployed). The user found "€49/month · €539/year" read like a conversion.

### D-203 — S46 closed, S77 Mollie self-serve subscriptions opened, 23 Nov

By the user: "I would like not to intervene. Customer choose himself."

S46 (Stripe, credits, annual) is closed. Credits were dropped on 13 Nov
(D-174), and yearly billing is now S74. It is replaced by **S77**:
self-serve subscriptions and payment with Mollie (NL, EU-licensed). The
customer picks plan and cycle, pays on Mollie's checkout, and the webhook
activates the account; RECOSA does nothing by hand.

Mollie over Stripe because:
- it is an EU company;
- it supports Bancontact and SEPA direct debit, the usual B2B payment
  methods in BE/FR/NL;
- subscriptions are included;
- there is no monthly fee.

Two points to settle when scoping:
- **invoices:** Mollie does not issue the customer's VAT invoice;
- **Peppol:** Belgian B2B e-invoicing has been mandatory since 1 Jan 2026.

Until S77 is built, the S74 flow stays as it is: the plan request is a
ticket, and the cycle is set in the back office.

### D-204 — Onboarding: Home follows the guide, Systems ranks its three ways in, 23 Nov

By the user: Home "is not very user friendly", a new user "should follow the
guide", and on Systems the scan, the common-tool list and "Add a system"
"seem not to have the same importance".

**Home.** Until the five getting-started steps are done, the page is in
onboarding mode:
- the guide comes first and renders at once, as "Set up {company} in five
  steps" with the current step boxed and one **Start →** button;
- the compliance status, document checklist, practices, activity summary and
  "What to do next" box sit behind a **Show my full status anyway** toggle;
- the step labels are now translated (they were English in FR/NL).

Once all five are done, the page is as before.

**Systems.** The three ways to add a tool are a funnel, and the page now
says so:
- a "Setup, step 2 of 5" banner when there are no systems;
- ① the website scan (the one run at company creation) first and open;
- ② the list, open on its own only when the scan has nothing to tick;
- ③ "Add by hand", a line and a button. The blank form no longer opens by
  default.

Also:
- with systems but no activities, a warning points to the Processing
  activities tab — the step needs both;
- with both and no gap assessment yet, "Setup step 2 done" and
  **Next step →**;
- the metrics row is hidden while the inventory is empty;
- the third tab reads "Controllers you process for (if any)" until there is
  one.

Checked locally on creagent, both modes, with the onboarding state forced by
a temporary override (removed). Nothing written to the database.

**Deployed the same day** (`deploy/update.sh`, → 97a5a3c; admin, app and quiz
healthy). Checked on app.recosa.eu: Creagent, 3 of 5 done, gets the guide
with step 2 current; Systems shows the step banner, ① open with the last
scan, ② open (no catalogue tool found), ③ "Add by hand", and "Controllers
you process for (if any)".

Follow-ups the same day, by the user:
- "by hand" became "manually" (7ac0e9d);
- ③ was a line with a button while ① and ② were boxes: "Why not use the same
  expanding box behaviour?" Now ①, ② and ③ are all expanders, all closed on
  arrival (① stays open after a scan). ③ holds the new-system form; editing a
  system stays below the table, and "➕ Add a tool manually" is gone.

### D-205 — Umami goals and funnels, 23 Nov

By the user: the events arrive (D-180) but nothing in Umami used them —
"not defined as a goal in Umami nor is it considered in the funnel".

- **Events received, last 90 days:** check_landing 20, quiz_completed 10,
  app_landing 5, scope_completed 4, cta_pricing 2, cta_contact,
  cta_free_check and cta_signup 1 each. No signup, email_confirmed or
  trial_started yet: no real signup since D-180.
- **Goals** (all "triggered event"): Checklist done (free check) =
  quiz_completed; Free check started = check_landing; Account created =
  signup; Trial started = trial_started; Subscription requested =
  plan_requested; Lead: waitlist form = waitlist_submit; Lead: contact
  form = contact_submit.
- **Funnels** (window 1440 min — Umami knows a visitor for a day only):
  Free check → trial (check_landing, scope_completed, quiz_completed,
  signup, email_confirmed, trial_started); Website → free check → account
  (cta_free_check, check_landing, quiz_completed, signup); Website → trial
  → subscription (cta_signup, app_landing, signup, email_confirmed,
  trial_started, plan_requested).
- **plan_requested is not sent yet** — the goal and the funnel's last step
  stay at 0 until the subscribe page sends it (or, with S77 Mollie, a paid
  subscription event replaces it).
- Campaign split needs no report of its own: Umami's UTM and Attribution
  reports use these goals, as long as posted links carry utm_* tags.

### D-206 — plan_requested sent to Umami, 23 Nov

By the user: "add it … as we will be adding Mollie very shortly".
`subscribe_view._request_plan` sends `plan_requested` (plan, cycle) once
the billing ticket is created; it reaches Umami on the next run's flush,
like signup and trial. Umami only, not funnel_events: the billing ticket
already records the request, and record_funnel_event's allow-list would
need a migration. With S77 Mollie, a paid-subscription event joins it.
Not clicked live (it would create a real billing ticket).

### D-207 — Monitoring says why an alert email wasn't sent, and how many were, 25 Nov

By the user, after RA-2026-0069 (FR only, "send email" on) reached no one:
production's only client is BE, so create_client_alerts made no alerts and
send_regulatory_alert returned with nothing to show. It now returns a
`note`, shown as a warning after approval: no client matches (with the
alert's regulations and countries), or already emailed to every matching
recipient (with the count). The success message gives the number of
recipients. Tested against dev data for both notes; not clicked in the admin.
Also removes the older "no matching clients" info line (4a9dc09), which the
note replaces and which would have shown alongside it.

### D-208 — Alerts from French and Dutch sources: English throughout, source language noted, 25 Nov

By the user, after RA-2026-0069 (CNIL, French): English summary, English
LinkedIn post, but the French title in the email and on the LinkedIn image.
Chosen over "everything in French": English everywhere, the link going to
the original article, and a line saying which language it is in.

- **`regulatory_updates.title_en`** (`migration_d208_title_en.sql`): the
  English title, NULL for English sources; `title` keeps the original. The
  monitor's analysis returns it; the manual form and the pending review have
  a field for it. `backfill_title_en.py` fills existing rows (dev: 9 done).
- **`i18n.alert_title` / `source_language_note`** used by: the alert email
  (title, subject, "Read the full document (in French)" in the reader's
  language), the client Alerts page ("Source article in French", translated),
  the LinkedIn draft prompt, the Buffer post's source line ("Source: CNIL
  (article in French)") and image card, the client report's regulatory
  section, and the Pulse feed (`title` English, `title_original` added,
  `language` still the source's).
- The admin review shows the English title with "Original title" under it.
- **Later (the user):** a Pulse in FR and NL needs three versions per item —
  title_fr / title_nl and the summaries alongside, the same pattern.
- Not done: marketing_updates (same mix possible; its LinkedIn source line
  gets the language note through buffer_view, the image still uses its
  title). English title editable only while pending.
- **Production needs, in order:** the migration, the code, the
  compliance-pulse function redeployed, then `backfill_title_en.py --write`.
- **Deployed 25 Nov** with D-207: migration, `update.sh` (f65afd1), the
  function copied into `volumes/functions` (previous copy saved as
  `/root/compliance-pulse-index.ts.20261125`) and edge functions restarted,
  backfill 13 items. Pulse feed checked: French items have English titles.

### D-209 — App logs kept across deploys, 25 Nov

By the user, after a real free-check visitor (kompas-it.be, 24 Nov) whose
session could not be traced: `update.sh` recreates the containers and
Docker's json-file logs went with them. app, admin and quiz now log to the
host's systemd journal (`logging: journald`, tag = container name), which
is on disk: `journalctl -t recosa-app-1 --since "2 days ago"`.
`docker compose logs` still works for the running container. Capped at
2 GB and 90 days (`deploy/journald-recosa.conf`, installed by `update.sh`):
the logs can hold e-mail and IP addresses. Cron jobs unchanged (already
`/var/log/recosa/*.log`). Caddy keeps no access log; not changed.

### D-210 — A new company starts with the last 60 days of alerts, 25 Nov

By the user ("fully agree"), from the onboarding discussion: alerts were
created only at approval, for the companies existing then, so a company
created today had an empty Alerts page. `create_client_record` now calls
`backfill_client_alerts`: every update approved in the last 60 days that
matches (`alert_matches`, the rule `create_client_alerts` already used:
a regulation in common, EU-wide or the company's country). Not emailed
(`email_sent` true), dated at the update's approval. Checked against dev
data without writing: a BE company with GDPR/NIS2/AI Act gets 16 of 20,
French-only items stay out.

### D-211 — No free accounts: every sign-up starts the trial, 25 Nov

By the user: a free account was an extra step with nothing to see behind it
(the first real visitor, kompas-it.be, stopped there on 24 Nov), and a
third kind of user. Revises D-115's "registered" stage.

- **App sign-up form:** `start_trial` with or without a plan (without one:
  the account's, Professional).
- **Free check sign-up** (`quiz_app._signup`): the trial starts at sign-up,
  not at the first login — the user: no account entitled to a full trial
  months later, and a mild sense of urgency. Not with an invitation code.
- **First login** (`app.py`), the safety net for a self sign-up still
  'registered' (from before D-211, or a failed start): the trial is counted
  from the sign-up date (`start_trial(since=)`), so a late first login gets
  what is left, or goes straight to 'expired'. The visitor (signed up 24
  Nov, no account row) gets a trial ending 8 Dec at their next login. Not
  admins, not invited colleagues, not members of someone else's company.
- **Wording:** the free check says "starts your 14-day free trial" and "has
  started" instead of a free account; Account page "Trial ended" / "No plan yet"; the back office's
  'registered' reads "Trial not started".
- **Deployed 25 Nov** with D-210 (9d2c9cc): apps healthy, the check app
  reads accounts with the service key (needed to start the trial), no errors
  in the journal. Not yet seen: a real sign-up starting its trial.
- **Agreed, not built yet:** an expired trial keeps read-only access to
  everything it built; five email flows (onboarding, trial ending, expired,
  payments, churned) with deletion at 60 / 120 days; a back-office
  lifecycle timeline; blocking an account; self-serve cancelling (S77).

### D-212 — Onboarding emails (flow 1 of 5), 25 Nov

By the user, as agreed the same day. `monitor_onboarding.py`, hourly
(`deploy/crontab`), for every account on trial, first 10 days:

| Day | Email |
|---|---|
| 0 | Welcome; first step: company profile (or "add your company") |
| 1 | Personal, plain text, from fabrice@recosa.eu, replies to him |
| 2, 4, 6 | The first setup step not done yet (one text per step) |
| 8 | 5 of 5: "You're set up" and what RECOSA does now; else "n of 5 done" |

- **Rules** (`onboarding.next_email`, `test_onboarding.py`): one per run, none
  within 20 h of the last; welcome first; otherwise the most recent due
  (missed ones are passed over, not sent late in a row); all five done →
  the wrap-up from day 2. Days from the trial's start.
- **Who:** the account owner, in their language (EN/FR/NL); not admins, test
  accounts, or people who used the stop link. `lifecycle_emails` records
  each send (`migration_d212_lifecycle_emails.sql`).
- **Stop link:** `?stop_emails=<signed token>`, works without logging in;
  sets `profiles.lifecycle_emails_off_at`. Payment and deletion warnings
  (later flows) ignore it.
- **The five steps** live in `onboarding.STEPS`; Home's guide now reads its
  labels and pages from there, so the guide and the emails can't drift.
- Links carry utm_medium=email, utm_campaign=onboarding, utm_content=<email>.
- `update.sh` now installs `deploy/crontab` when it changed.
- Checked: tests (schedule, stop link, every email × language × progress),
  a preview of all six, a dry run and the step queries on dev.
- **Deployed 25 Nov** (migration, code, cron). The first run of the new
  `update.sh` was still the old copy (bash reads the script as it runs, and
  `git pull` had just replaced it), so the crontab was installed by hand;
  `update.sh` now pulls, then re-runs itself. Production dry run: one trial
  account (the admin's), nothing to send. The stop link's message was lost
  to the login screen's rerun; now kept for the session (checked locally,
  valid and invalid link).

### D-213 — Trial-ending emails (flow 2 of 5), and "Choose your plan" during the trial, 25 Nov

By the user. Takes over from onboarding at day 10:

| Day | Email |
|---|---|
| 10 | "4 days left": what the company built (systems, activities, documents,
  score, alerts — only those it has), prices, "subscribing keeps it all" |
| 13 | "Your trial ends tomorrow": everything is kept, choose a plan |

- Both link to **"Choose your plan"** (`/subscribe`, hidden from the menu):
  a trial user had no way to choose a plan before the trial ended (the
  subscribe page showed only once expired, the Account page offered only
  upgrades). `render_subscribe` now has a trial mode ("Your free trial ends
  on …") with the same plan cards and plan request; the Account page shows
  "Choose my plan" during the trial.
- **One job for both flows:** `monitor_onboarding.py` → `monitor_lifecycle.py`
  (cron updated; log `/var/log/recosa/monitor_lifecycle.log`). One email per
  account per run, none within 20 h of the last of any flow.
- Neither email says "read-only": that access after the trial is agreed but
  not built. The stop link is honoured (they are reminders).
- Checked: `test_lifecycle.py` (schedule, dates in EN/FR/NL, every email),
  figures against dev companies, dry run, preview. Not seen: the
  "Choose your plan" page logged in as a trial user.
- **Deployed 25 Nov** (e653a6f): `update.sh` installed the renamed cron line
  itself (its re-run after pull works). Production: tests pass, dry run has
  nothing to send (the only trial is the admin's), apps healthy, no errors.
  An email link logged out keeps /subscribe through the login screen.

### D-214 — Expired-trial emails (flow 3 of 5), 25 Nov

By the user. Days from the trial's end:

| Day | Email |
|---|---|
| 0 | "Your trial has ended": everything kept, choose a plan, prices |
| 7 | Regulatory updates since the trial ended, and how many concern them |
| 21 | Personal, plain text from fabrice@recosa.eu: "What stopped you?" |
| 45 | Deletion warning (deleted on day 60) — **written, not sent** |
| 55 | Last warning — **written, not sent** |

- **The deletion warnings stay off** (`expired_trial.DELETION_ACTIVE`):
  nothing deletes an account yet, and an expired account cannot open its
  documents to download them (read-only access after the trial is agreed,
  not built). They go on with the deletion job and read-only access.
- **Trials past their end are switched to 'expired' by the job**: the app
  did it only at the owner's next login, so an owner who never came back
  stayed "on trial" for ever (in the back office too).
- The stop link stops the win-back emails (0, 7, 21), not the deletion
  warnings.
- `monitor_lifecycle.py` now runs flows 1–3; `test_lifecycle.py` covers
  flow 3 (schedule, opt-out, deletion switch, every email × language).
  Dev dry run: two test accounts (ended 2 days ago) would be switched and
  get "ended". Production: the admin's own trial ends 26 Nov 22:59 UTC and
  will then show as expired (an admin keeps full access).
- **Deployed 25 Nov** (2f2ff06): tests pass on the server, dry run has
  nothing to send or switch yet, apps healthy, no errors.

### D-215 — Read-only access after the trial, 25 Nov

By the user (agreed earlier the same day): an expired trial keeps seeing and
downloading everything it built, and changes nothing — the nudge to
subscribe. Before, it saw only its free check result and the subscribe page.

- **Who:** an expired account's owner with a company (`app.py`,
  `read_only`). Without a company there is nothing to see: the subscribe
  page as before. Admins and members of someone else's company: unchanged.
- **Full menu, a banner on every page** ("Your trial has ended: RECOSA is
  read-only… Choose my plan"); the Assistant stays behind the subscribe page.
- **`readonly.py`: one guard on the database clients.** In a read-only
  session `get_supabase()` and `get_supabase_admin()` come wrapped: insert /
  update / upsert / delete and storage uploads/removals raise
  `ReadOnlyError` and are not sent; reads, downloads and signed URLs pass.
  Still writable: sign-in and profile, support and the plan request, billing
  company details, alerts marked read, funnel counts. Jobs have no session:
  never read-only.
- **Raising, not a silent empty result:** the first version returned an
  empty result; the company page then said "Saved." and showed the new
  value. Now each page's own "Could not save…" path runs, with a plain,
  translated reason, plus a notice that survives the page's reload.
  `task_events` (the action plan's history, written while it draws) is
  refused quietly.
- **Nothing new generated, no AI cost:** `readonly.check()` before every
  Mistral call (documents, gap assessment, drafting, translation, assistant),
  at the start of template generation and `build_docx`, and on the website
  audit's Run. The branding sample isn't built in read-only.
- Checked: `test_readonly.py`; locally with a dev test account
  (readonly-test@example.com, expired, a company): all 19 pages load
  without error, banner shown, Assistant locked, a company-profile save
  refused with the message and the database unchanged.
- Not yet: members of an expired owner's company keep full access (as
  before); the deletion warnings (D-214) still wait for the deletion job.
- **Deployed 25 Nov** (f151530): read-only, lifecycle, onboarding and i18n
  tests pass on the server; apps healthy, no errors. No account on
  production is read-only yet (the only one is the admin's, never read-only).

### D-216 — Back office: the Lifecycle page, 25 Nov

By the user ("where can I see all that?"): the timeline agreed earlier the
same day. Admin → Lifecycle (`pages_admin/lifecycle.py`, logic in
`lifecycle_view.py`):

- **Counts:** free-check visits (30 days), trial, customers, drop-outs,
  churned, trial not started.
- **Prospect funnel** (30 days): visits → scope → results → sign-ups.
- **One lane per stage**, its emails as dots on their days, read from the
  flows' own schedules (dashed: not sent yet — the deletion warnings, the
  churned flow); each account a chip on its current day.
- **Accounts table:** stage, day, emails sent, last email, next planned (as
  the job decides it: welcome first, then the most recent due), stopped
  emails. "History" opens sign-up, company, every status change, every
  email sent, opt-out, last sign-in.
- Admin and test accounts hidden unless asked. Sign-ups with no account
  (free check before D-211) show as "Trial not started".
- Checked: `test_lifecycle_view.py`; the page run headless and in a local
  demo against dev data (2 drop-outs, 3 not started, 75 visits); history
  of a dev test account. Fixed on the way: next planned said "day 7" when
  the day-0 email was still due; the row click needed a row action.
- **Deployed 25 Nov** (26b35a8): the page runs on production data without
  error — 15 free-check visits in 30 days, 1 sign-up without a trial (the
  visitor), the admin's own trial when admin accounts are included.

### D-217 — Blocking an account, 25 Nov

By the user ("fraud, paid with a stolen card"), as agreed the same day.
Admin → Companies → an account → Subscription tab → "Block this account".

- **Block:** a reason is required, and a tick to confirm. The account goes to
  the new status **blocked** (`migration_d217_blocked.sql`), the reason in
  its history ("Blocked: …"), and its owner is **banned at the login
  service** (GoTrue `ban_duration`): no new sign-in, and an open session
  fails its next token refresh. The app also signs a blocked owner out at
  the next click. Either way the login screen says "This account has been
  blocked. If you think this is a mistake, write to fabrice@recosa.eu."
- **No email** to a blocked account's companies: regulatory alerts, the
  heartbeat, training reminders, incident reminders and scheduled website
  audits skip them (`blocked_client_ids`); the lifecycle emails only go to
  trials and expired trials. **Nothing is deleted** (evidence).
- **Unblock:** choose the status to give back; the ban is lifted. The
  plan/status form stays closed while blocked, so a block is only undone
  this way.
- Lifecycle page: a Blocked count and stage.
- Checked on dev with the test account: block → "User is banned" and the
  message at the login form; blocked during an open session → signed out
  with the message on the next click (it was lost to the login screen's
  redraw at first; now kept until the next login); block and unblock
  through the Companies forms (headless). Left unblocked.
- Not covered: members invited to a blocked account's companies keep their
  own sign-in (only the owner is banned).
- **Deployed 25 Nov** (3dd0b94, migration first): tests pass on the server;
  Companies (block form shown) and Lifecycle (Blocked: 0) draw on production
  data without error; the heartbeat dry run runs with the blocked filter.

### D-218 — The website-drift crawl, 26 Nov

By the user ("can you make the website-drift crawl"), the check D-188 left
out of S67. Is the privacy or cookie policy on the company's website the
version in force? A policy adopted but not published informs nobody (Art. 12).

**Decided by the user (26 Nov):**
- **Where the policy is:** the client gives the web address (new
  `client_documents.published_url`, asked when a policy is put in force, and
  editable on an in-force row of the Documents page); left empty, RECOSA
  looks for it: homepage links whose address or text names the policy, then
  the usual paths.
- **No JavaScript:** a plain fetch, no headless browser on the server. A
  page with no readable text is reported as "could not be checked", never as
  "not found" or "differs".

**`website_drift.py`.** Compares word 5-grams of each stored version (the
.docx, the newest 6 per language, in force and superseded, all languages)
with the page: the share of the version found on the page (containment, as
the page also carries the site's menu and footer). Measured on creagent's
stored versions: distinct versions 0.11–0.34, identical 1.00, so MATCH 0.6;
unrelated public pages (APD, Mozilla) ~0, so below 0.15 is "not found"
rather than naming a random page as the policy. v2 against v3 one clause
apart: the page shows the older version when it carries clearly more of the
older one's own text (margin 0.2). States: matches, older, differs,
not_found, unreadable. Pages identical to the homepage are dropped: many
sites (creagent.be) answer every path with the same catch-all page.

**Where it runs.** Nightly in `monitor_heartbeat.py`, before the rules; the
result is stored in `clients.website_drift` (jsonb), and
`heartbeat.website_drift()` turns it into findings (one key per document
type, `heartbeat:drift:<type>`, whatever the state, so a change of state
does not email the owner again). The action plan reads the stored result,
never crawls, and reads it from the database, not the caller's client row:
some pages pass a partial row, and a missing value would make the
reconcile close the drift findings. A page that cannot be reached that
night keeps the previous result.

**Tested:** `test_website_drift.py` (matching inside menu and footer, one
clause apart, identical versions, unrelated and partial pages, another
language, catch-all and other-site links, the finding keys); every other
test script passes. Dev: migration applied (`migration_d218_website_drift.sql`);
dry run on dev: creagent.be (a JavaScript site in an iframe) → privacy and
cookie "could not be checked", alongside its existing system finding; no
errors. Discovery checked on two public sites: their real policy pages found.

**Not checked:** the Documents page field in the app (not signed in); a
"matches" or "older" on a real site, as no company on dev publishes a
generated policy.

- **Deployed 26 Nov** (31ce48a, migration first, then `NOTIFY pgrst`, then
  `deploy/update.sh`): app, admin and quiz healthy; the tests pass on the
  server. Production dry run: the one company (www.creagent.be) has a
  privacy policy in force; its site is unreadable without JavaScript, so
  `heartbeat:drift:privacy_policy` opens and **the owner is emailed at the
  next 03:40 UTC run, the real email S67 still needed.**

### D-219 — Link previews say RECOSA, not Streamlit, 26 Nov

By the user: a LinkedIn post linking check.recosa.eu showed a "Streamlit"
card. Previews read the raw HTML — Streamlit's own index.html, titled
"Streamlit", with no Open Graph tags; `st.set_page_config` sets the title in
JavaScript, which crawlers do not run.

- `deploy/streamlit_head.py`, run at image build (next to the Umami edit,
  D-175): `<title>RECOSA</title>`, a description, og:title "RECOSA — Free
  compliance check", og:description, twitter:card summary. Idempotent.
  `.dockerignore` keeps `deploy/` out, so one exception lets the script in
  (the first build failed on it; update.sh stopped before restarting
  anything).
- One image for the three apps, so all three carry the same tags, written
  for the free check — the only one linked publicly. No og:url (shared), no
  og:image: no logo file in the repo, and recosa.eu has none either.
- **Deployed 26 Nov** (d01626c): the tags served to a LinkedIn user agent
  on check.recosa.eu; app, admin and quiz healthy. LinkedIn caches previews:
  refresh through its Post Inspector.

### D-220 — An approved alert shows how many users it was emailed to, 27 Nov

By the user: after sending an alert, the item in the back office didn't say
how many users it went to. D-207 only showed that once, in the message after
approval, gone on the next rerun; nothing on the item read it back.

- The approved view of a regulatory item now reads `client_alerts` for it:
  "Emailed to N users" (with "of M matched" when some weren't emailed),
  "Not emailed · M users matched" when "Send email" was off, or "Matched no
  client". Users, not rows: one user with two companies has two alert rows
  (RA-2026-0056 on dev: 2 rows, 1 user). A "Recipients" popover lists the
  emails.
- Counts checked against dev data; not clicked in the admin.
- **Deployed 27 Nov** (8caa71c, `deploy/update.sh`): app, admin and quiz
  healthy.

### D-221 — Accepting the terms is recorded; the legal texts brought up to date, 27 Nov

By the user, after the email review found two gaps: the app's sign-up
checkbox for the Terms of Service and Privacy Policy was required but never
saved, and the free check's sign-up (which creates an account and starts a
trial since D-211) had no checkbox at all — the one real user signed up
there and never accepted the terms.

- **`terms_acceptances`** (`migration_d221_terms_acceptances.sql`): user,
  email, terms and privacy versions, source, date. Append-only, no foreign
  key: kept after the account is deleted, as proof of what was agreed.
  `terms.py` records and reads it; versions in `TERMS_VERSION` /
  `PRIVACY_VERSION`, to be set to the publication date.
- **Both sign-ups record it**; the free check gets the required checkbox.
- **At login**, an account with no record (not admins) accepts once before
  anything else: kompas-it.be will at its next login. Fails open if the
  table can't be read. Writable in read-only (`readonly.WRITABLE`).
- **Free-check small print** now says the email is also used for emails
  about the trial and the account, which can be stopped; news only with
  the second box. It promised "updates only if you tick the box", which
  the after-trial emails contradicted.
- **Legal drafts, not published** (`docs/legal/`): the privacy policy names
  the controller (CREAGENT SRL — the live page said "a sole trader" and no
  name), describes the trial and account emails and replies to them, and
  gives retention after a trial and what is kept after deletion. New
  `terms-of-service.md` from the live page: CREAGENT SRL (not "sole
  trader"), a free-trial section, emails, credits removed (none exist).
  To publish only with the deletion job; enterprise number and three
  retention periods to confirm.
- The website's privacy policy was not generated by RECOSA: it is the hand-
  kept `docs/legal/privacy-policy.md` (D-196). Creagent's RECOSA-generated
  policy (in force since 18 Nov) records no processing yet — Creagent's
  inventory in RECOSA is empty.
- Decided with the user for the email rework (not built yet): replies to
  support@recosa.eu, turned into tickets (its own sprint); the personal
  feedback emails reply to fabrice@; copyright line "© CREAGENT SRL".
- Checked: record and read on dev; read-only, i18n, lifecycle and
  onboarding tests. The login prompt and the free-check checkbox not
  clicked.
- **Deployed 27 Nov** (7a9fee0, migration first, then `deploy/update.sh`):
  app, admin and quiz healthy; the app reads the new table on production
  (an unknown user is "not accepted", so the check isn't failing open);
  read-only and i18n tests pass on the server; no errors in the app or
  quiz logs. The legal drafts are not published.

### D-222 — An expired trial: read-only, then no access, then deleted on day 60, 27 Nov

By the user ("go for the deletion job ... with an intermediate no-access
phase of 15 days", option A: within the 60 days). Takes on the trial half of
S70 (GDPR deletion); deleting a paying customer's account (flow 5, 120 days)
and a user's own "delete my account" stay in S70.

| Days after the trial | Access | Email |
|---|---|---|
| 0–45 | read-only (D-215) | 0 ended, 7 missing, 21 why (win-back, stoppable) |
| 38 | | **access_closing**: closes on [date], download now |
| 45–60 | **none**: the subscribe page only, with the deletion date | 45 **access_closed**: deleted on [date] |
| 60 | **deleted** | **deleted**: done, what is kept |

No reminder at day 55: written first, then dropped by the user the same day
— the day-45 notice already gives the date, and another warning after it
would make that date look less than certain.

- **Dates fixed by the first notice** (`accounts.access_closes_at`,
  `delete_after`): access closes no sooner than 7 days after the notice,
  deletion 15 days after that. A late job pushes the dates back instead of
  skipping a notice; an account the job never emails (admin, test, no email)
  gets no dates, so is never closed or deleted. The notices ignore the stop
  link. App, emails and deletion read the same dates.
- **Deletion** (`account_deletion.py`, `migration_d222_trial_deletion.sql`):
  files first through the storage API (`account_deletion_files`), then
  `delete_trial_account` in one transaction: companies and everything in
  them, the account, the sign-in (cascading to the profile and every
  user-keyed row, support requests included), free-check leads. Both run
  `assert_trial_deletable` first: an expired trial past its date, never a
  plan (or a block) in its history, not an admin's, no document under legal
  hold. **Kept:** `terms_acceptances` (D-221) and the new
  `email_suppressions` (an owner who had stopped the emails). Members
  invited to the companies lose access; their own sign-ins stay.
- **The audit trail (D-128, the decision S70 carried):** it ends with the
  company. `audit_log_immutable()` lets a DELETE through only inside
  `delete_trial_account`'s transaction (a transaction-local setting) and
  only for that account's rows; UPDATE and every other DELETE stay refused
  (checked on dev). `account_periods` already allowed it once the account
  is gone.
- The job deletes before its 20-hour pacing, then emails "deleted" (captured
  before: the profile goes). `--dry-run` lists what it would delete.
- Email texts: the "ended" email now says read-only meanwhile; the notices
  say what is kept (the user's review, 27 Nov). Lifecycle page: the notices
  and the deletion shown live. Legal drafts: the three phases; support
  requests deleted with the account (the database cascades them), not "3
  years".
- **Found and fixed on dev:** a refused deletion had already removed the
  files (the check ran only in the second step); the checks now run before
  any file goes, and a refusal leaves the file (tested).
- The deletion needs both notices sent; a failed send holds it back until
  the job's next try succeeds.
- **The "deleted" email asks why** (the user, 27 Nov): one line, "what
  stopped you from continuing?", replies to fabrice@ (new `reply_to`: still
  from RECOSA). Not to an owner who stopped our emails. No separate email
  after the deletion: that would mean keeping the address just to ask.
- **Deployed 27 Nov** (eef50a4, migration first, then `deploy/update.sh`):
  the audit log still refuses a DELETE outside the function on production;
  app, admin and quiz healthy, no errors; lifecycle, lifecycle view, i18n
  and read-only tests pass on the server; the hourly cron line in place.
  Production dry run: one expired account (the admin's), nothing to send,
  close or delete. **The privacy policy and terms drafts can now be
  published** (enterprise number and two retention periods to fill in).
  *Update 30 Nov:* both filled in and confirmed 27 Nov, and both texts
  published on recosa.eu the same day (f24b716).
- Checked: `test_lifecycle.py` (phases, dates, late notices, deletion due,
  every email × language), `test_lifecycle_view.py`; on dev, a throwaway
  account with a company, a system, a file, a log entry, a lead, a terms
  record and an opt-out: refused before its date (file kept), then deleted —
  nothing left but the terms record and the suppression. Job dry run on dev.
  Not clicked: the app in the no-access phase.

### D-223 — The lifecycle emails after the user's review, 27 Nov

The user's review of the 18 emails (the same day, before D-221):

- **Every email:** the header reads "RECOSA, your AI-powered EU compliance
  co-pilot" (in the reader's language, alerts and notifications too); the
  footer adds "© {year} CREAGENT SRL · RECOSA · recosa.eu".
- **Footers say "signed up", not "subscribed"** (that means paying): an
  onboarding one for the welcome, a trial one, and "because you tried RECOSA"
  after the trial.
- **Welcome, rewritten:** thanks, the trial and its end date, four things
  RECOSA does, "you don't need to be an expert", the first step with its
  button in the text, "nothing you do now is lost", "just reply".
- **Step reminders (days 2, 4, 6):** "N days left in your trial — Step n",
  opening "Don't forget: your trial is running…"; progress under the button.
- **Day-1 note from Fabrice:** no footer (a service email; the stop link
  still stops it). The day-21 "What stopped you?" keeps a way out, as a P.S.
- **Day 10:** documents "out of" the total for the company's regulations
  (`obligations.documents_for_regulations`), with how many are in force, and
  how many are left to write; nothing built: "your regulations call for N
  documents". **Prices:** one line from `pricing.py`, monthly and yearly
  ("from €49 a month, or €539 a year"); the plans are on "Choose your plan".
- **"Trial ended":** read-only until [day 45], then access closes, deleted on
  [day 60] — the dates D-222 made real.
- **Replies:** `SUPPORT_REPLY_TO` (a server setting) sends replies to the
  lifecycle emails there; unset, they go to the sending address as before.
  The personal ones and the deletion email's question reply to fabrice@.
  To set once support@recosa.eu exists (tickets from it: its own sprint).
- Checked: onboarding and lifecycle tests (new: welcome content, days left,
  tagline in Dutch, copyright, reply-to on and off, "out of", prices), i18n
  (34 new FR/NL texts). Review page: `docs/research/lifecycle_emails_review.html`.
- **Deployed 27 Nov** (fae3d47, `deploy/update.sh`): app, admin and quiz
  healthy, no errors; onboarding, lifecycle, lifecycle view and i18n tests
  pass on the server; job dry run: nothing to send (the only account is the
  admin's). `SUPPORT_REPLY_TO` not set yet.

### D-224 — The Italian and Spanish data protection authorities as regulatory sources, 27 Nov

By the user, after looking at gdpr.news (not added: anonymous, the domain for
sale, speculative "predictions", second-hand and slow — its news comes from
the EDPB, the DPAs and NOYB).

- **Garante Privacy (IT)**, `garanteprivacy.it/o/gpdp-rss/rss?t=news`, and
  **AEPD (ES)**, `aepd.es/noticias/feed.xml`: regulatory, GDPR, countries IT
  and ES. With no client there, an item reaches clients only if marked
  EU-wide at approval. Both feeds fetch from the server (10 and 20 items).
- **Italian sources:** the monitor accepts "it" (an English title, D-208) and
  the alert says "source in Italian" (FR/NL translated). Spanish already was.
- **Then, the same day: AP (NL)**, `autoriteitpersoonsgegevens.nl/feed/article/rss.xml`
  (Dutch), and **CNPD (LU)**, `cnpd.public.lu/fr/actualites.rss` (French; no
  link on the site, the public.lu feed address; served as text/html but valid
  RSS): regulatory, GDPR, NL and LU — clients there get them as alerts. 10 and
  20 items fetched. The CNPD feed also lists its workshops (future dates,
  "//COMPLET//"): the analysis should mark them not relevant; reject any that
  reach the queue.
- **NIS2, the same day (by the user):** **NCSC (NL)** news,
  `feeds.ncsc.nl/nieuws.rss`, and **NCSC (NL, Advisories)**,
  `advisories.ncsc.nl/rss/advisories` (the feeds its RSS page lists; like CCB
  and CCB Advisories for BE); **CIRCL (LU)**, `circl.lu/pub/rss.xml`, the CSIRT
  for companies (technical reports on critical vulnerabilities). Regulatory,
  NIS2; 20 items each. The advisories feed is busy (several a day).
- **ILR (LU, NIS2)**, Luxembourg's NIS2 authority: its `/feed/` is empty and
  its news page loads by JavaScript, but WordPress serves the news as RSS at
  `ilr.lu/feed/?post_type=actualite` (not linked on the site). It also
  regulates energy, telecoms and post, so `filter_keywords` keeps NIS2 items
  only (nis 2, nis2, ilr/n, cybersécurité/cybersecurity, sécurité des
  réseaux, incident…; not "niss", which matches "fournisseur"): 1 of the 10
  current items kept, "Operational guidance for incident handling".
- **ANSSI (FR)**, `cyber.gouv.fr/actualites/rss/`: France had no NIS2 source.
- **CERT-FR: see D-225.**
- **Deployed 27 Nov** (b1b0881): apps healthy.

### D-225 — The regulatory monitor skips items older than 30 days; CERT-FR alerts, 27 Nov

By the user. CERT-FR's alerts feed lists alerts from 2015 and 2024 (an
update keeps its first date): with no age limit, the first run would have
summarised them (Mistral cost) and queued them.

- `monitor.too_old()`, `MAX_ITEM_AGE_DAYS = 30`: applied to every source
  right after fetching, before the repeat checks and the summary. An item
  without a readable date is kept (as before); future dates (CNPD's events)
  are kept. `test_monitor_age.py`.
- **CERT-FR (Alerts)**, `cert.ssi.gouv.fr/alerte/feed/`: regulatory, NIS2, FR —
  the critical alerts, the counterpart of the CCB and NCSC advisories. Today:
  20 fetched, 0 within 30 days, so nothing until a new alert. Its "avis" feed
  (20 within 30 days, all routine patch notices per Linux distribution) is
  not added.
- **Deployed 27 Nov** (fb1ce6f): apps healthy, the test passes on the server.
  20 regulatory sources now.

### D-226 — A monitored item is never published after it was found, 30 Nov

By the user: "Data Protection Basics: Artificial Intelligence — CNPD (LU)"
(a //COMPLET// workshop) read found 28 Nov, published 15 Dec. The CNPD feed
gives a workshop's event date as its pubDate (D-224 noted the future dates).

- `monitor.published_at_for()`: a date after the day found is stored as
  unknown (null), so the review page falls back on the date found. Used for
  every saved regulatory item and the skip_if_covered comparison. The
  marketing monitor's `_parse_date` does the same. Compared by **day (UTC)**:
  CNIL stamps its items 12:00 on the day, often after the morning run found
  them (4 such rows on dev, kept).
- The two manual "Published date" fields on the back office Monitoring page
  stop at today.
- `migration_d226_published_not_after_found.sql`: clears the published date
  of rows already stored with a later day than found, and adds a check
  constraint on `regulatory_updates` (vs `detected_at`) and
  `marketing_updates` (vs `created_at`), so nothing else can write one.
- The workshops themselves should still be rejected in review (D-224); this
  only fixes their date.
- Checked: `test_monitor_published.py`, `test_monitor_age.py`; migration
  applied on dev (no row to clear there), a future date refused by the
  constraint.
- **Deployed 30 Nov** (81eb995, migration first, then `deploy/update.sh`):
  the migration cleared 3 production rows, all CNPD (LU) workshops found
  28 and 30 Nov with event dates 7, 10 and 15 Dec; both constraints in
  place. App, admin and quiz healthy, no errors in their logs; the new test
  passes on the server.

### D-227 — A daily email to the owner: monitoring updates to approve, 30 Nov

By the user: after the morning monitoring runs, an email to the owner's
recosa.eu address with how many regulatory and marketing updates wait for
approval.

- `review_queue_email.py`: counts `regulatory_updates` and
  `marketing_updates` with status pending or url_flagged (a link to check,
  also waiting on a decision, noted in the body). Subject e.g. "RECOSA: 26
  regulatory and 32 marketing updates to approve"; a button to the back
  office Monitoring page. To `OWNER_ALERT_EMAIL` (already set on production,
  as for owner_alerts.py), through Brevo. Sent every day, a zero included,
  so a missing email means the monitors did not run.
- Cron: the 07:00 UTC line now runs it after `monitor_marketing.py`,
  joined with `;` so it is sent even when a monitor failed.
- Checked: `test_review_queue_email.py`; a dry run on dev (30 regulatory,
  61 marketing, 50 of them with a link to check).
- **Deployed 30 Nov** (bbabf52, `deploy/update.sh`): the new cron line is
  installed; app, admin and quiz healthy; the test passes on the server. One
  real email sent from production (Brevo accepted it): 89 regulatory (31
  with a link to check) and 6 marketing (3) to approve.

### D-228 — Opportunities monitor: events, awards, competitions, calls, 1 Dec

By the user: the Apply AI Summit (Commission) and AI Boost
(aiboost-project.eu) were missed. A weekly search for events, awards,
competitions and calls in AI and compliance tools (the user first said twice
a month, then once a week).

- `monitor_opportunities.py`: the marketing monitor's machinery — the
  queries are `monitoring_sources` rows with `monitor_type = 'opportunities'`
  (8 to start: EU Commission AI events, EU calls for AI SMEs, AI startup
  awards, RegTech/privacy awards, compliance conferences, Belgium,
  France/Luxembourg, big tech events with startup programmes), each run
  through the Mistral search agent, then one Mistral Large call per source
  judges which are worth RECOSA's time (training courses, scientific
  symposia, unrelated sectors and policy papers out). Links checked
  (`url_validation`, a failing one saved as url_flagged); anything already
  closed dropped; repeats skipped by link or by name, years ignored, against
  every row ever found, so a dismissed one never comes back. An empty answer
  is asked once more: the agent is not steady (the same query gave 0 items,
  then 4).
- `migration_d228_opportunities.sql`: the `opportunities` table (kind, name,
  organiser, dates, **deadline**, location, cost, link, summary, why,
  open to a startup, status new / interested / applied / dismissed /
  url_flagged, notes; RLS on, service role only), `opportunities` allowed in
  `monitoring_sources` and `monitor_runs`, the 8 sources.
- Back office → Monitoring → **🎟️ Opportunities** (`opportunities_view.py`):
  Run now; "Closing soon" banner; Open / Dismissed / Past; the table sorted
  by deadline (or the event's date), a row opens its details and notes, its
  ⋮ menu sets the status. Sources and Run history list the new type.
- `review_queue_email.py`: the daily owner email adds "Opportunities: N new
  to look at" and lists each open one (new, link to check, interested)
  closing within 14 days; then the subject ends "· N opportunities closing
  soon".
- Cron: Mondays 06:00 UTC, before the 07:00 monitors and the email.
- **Queries, tested on dev:** the long ones listing many organisations came
  back empty (EU Commission, Belgium); short concrete ones work. The EU
  Commission query found the Apply AI Summit 2027, the AI Pact and Apply
  AI webinars and the AI-BOOST AI Challenge Competition "deadline 25 Feb" —
  **that deadline was invented**: the competition's own page says it is
  closed (found the same day, see the pages below).
- Checked: `test_monitor_opportunities.py`, `test_review_queue_email.py`;
  migration applied on dev; two real runs on dev (2nd: 36 found, 10 new,
  4 with a link to check, 0 errors); the tab rendered with dev data in a
  local page (details, status change); the email's dry run. **Not checked
  in the back office itself** (needs a login). The links flagged on dev
  looked invented (e.g. "Code & Compliance 2027 — FOSDEM Edition"): treat
  "Link to check" rows with doubt.
- **Deployed 1 Dec** (9358609): pulled, the migration applied on
  production's database (`psql -v ON_ERROR_STOP=1 -1`: table, RLS on,
  both constraints, 8 sources), `NOTIFY pgrst, 'reload schema'`, then
  `deploy/update.sh`. The cron line is installed (Mondays 06:00 UTC); app,
  admin and quiz healthy, no errors in their logs; both tests pass on the
  server; the email's dry run on production reads the new table
  ("Opportunities: 0 new to look at").
- **First production run, 1 Dec** (by request): 39 found, 5 new, 2 with a
  link to check. It showed a bug: "Compliance and privacy conferences" lost
  its 6 items to a Mistral 520 on the assessment, and they still counted as
  seen, so later sources skipped them as "Known". Fixed: a failed or
  unreadable assessment is tried once more; items count as seen only once
  judged; repeats within one source's answer are caught too. Academic
  conferences (calls for papers, IEEE/ACM/EAI) now named among the "not
  worth it"; the two such rows from the first run (SYSAI, EAI GOODTECHS)
  removed. Deployed (14db122); a second run: 29 found, 5 new, 2 with a link
  to check, 0 errors — 12 opportunities on production. **Open:** the EU
  Commission query came back empty twice on both production runs (it worked
  on dev); the search agent alone is not reliable for the Commission's own
  events pages.
- **Pages read directly, same day** (by the user's go-ahead): an
  opportunities source with fetch_type "scrape" is a page — its main text,
  each link written "label <url>" (`page_text`), from which Mistral Large
  lists the items still upcoming or open (`read_page`, tried twice), told
  not to invent anything; then the same screening, link check and repeat
  check. `migration_d228_opportunity_pages.sql` adds three: the
  Commission's events calendar (every DG CONNECT event, full dates — it
  lists "Product Cybersecurity: Making CRA a Reality", 11 Dec, which no
  search found), the AI Pact events page, AI-BOOST's news. Tried on dev:
  the calendar gave 7 upcoming events; AI Pact and AI-BOOST gave none,
  rightly (no webinar announced; the challenge closed). The Apply AI
  webinars page was left out: no years on its dates, and the model put
  past webinars in 2027.
- **Deployed the same day** (e2bf716): the pages migration on production
  (3 sources), `deploy/update.sh`, apps healthy, test passes on the server.
  Third production run: 53 found, 10 new, 5 with a link to check, 0 errors;
  the calendar gave 8 events and the screening kept "Product Cybersecurity:
  Making CRA a Reality" (11 Dec). 27 opportunities on production (18 new,
  9 with a link to check). The "EU Commission — AI events and summits"
  search query came back empty a third time; the calendar page now covers it,
  so it is switched off (by the user, on production and dev; still listed
  under Sources, can be switched back on).

### D-229 — S76 live: the NBB's Authentic Data service answers, 2 Dec

The NBB's CBSO technical guide (v0.94.00, Dec 2021) was read against
`nbb_accounts.py`, then the first real calls were made with the key
(subscription "NBB CBSO Web Services – Authentic Data", active).

**Found:**
- the guide writes `ExerciseDates.startDate`/`endDate` in lower camel case;
  the code read `EndDate`, so the year end was always empty and the newest
  filing was chosen by deposit date alone. Both casings are read (4aaa1f0);
- the gateway (Azure Application Gateway) answers **403** to requests'
  default `python-requests` User-Agent, before any key check; the same call
  from PowerShell worked. Calls now send `User-Agent: RECOSA/1.0`;
- PDF-only filings (models ending in `-p`: the NBB's own `m211-f-p`,
  Colruyt's consolidated `m120-f-p`) have `AccountingDataURL: null` and
  their `accountingData` answers 404 "pdf model has no published json
  xbrl". The newest filing *with* data is now used; a company with only
  PDF filings shows no filed size;
- the figures' JSON is `{"Rubrics": [{"Code", "Value", "Period": "N" |
  "NM1", "DataType", ...}], "Administrators", "Shareholders", ...}`; only
  the `Rubrics` list is read now. The rubric codes held: `9087`, `1003`, `70`.

- Checked: `test_nbb_accounts.py` (real shape, PDF-only skip, `endDate`);
  live on Colruyt (0400.378.485): year to 31 Mar 2026, 4,183.3 FTE,
  €930 M turnover, model `m02-f`.
- **Deployed 2 Dec** (cb0225f): `NBB_CBSO_KEY` added to the server's
  `deploy/.env` (backup `deploy/.env.bak-nbb`), then `deploy/update.sh`;
  app, admin and quiz healthy; the test passes on the server and the same
  Colruyt lookup returns the same figures from production. The S76 "To go
  live" steps are done; the heartbeat now refreshes Belgian companies'
  filed figures instead of skipping them.

### D-230 — Free check: first page counted answer by answer, and an A/B test, 2 Dec

By the user, after comparing Umami and the back office: 8/13 "free check
started" and 0/13 "checklist done" (Umami Goals, last 24 hours).

**Found (no change needed):**
- Umami and `funnel_events` agree where both see the same thing (30 days:
  quiz_completed 10/10, results_viewed 1/1); ours count more landings
  (ad blockers, and pairs of visits seconds apart, not explained: a plain
  load records one).
- Since 23 Nov: 41 visits → 5 finished step 1 → 0 checklists → 1 result
  and signup (possibly a test). All 10 quiz_completed are from 18 Nov,
  within 40 minutes: tests. No real visitor has completed a checklist.
- check.recosa.eu (Umami, 30 days): 44 visitors, mostly from LinkedIn,
  43% in the LinkedIn app's own browser, 66% Belgium, about 1 min on the
  page. The page shows in about 2 s; Umami's script (3.7 s that day) does
  not hold it up.
- The sector list only decides NIS2 (and whether its check is offered);
  for a small company any listed sector gives the same "Possible" as
  "Not sure".

**Built:**
- Step 1's questions are out of the form: the first answer to each
  records `scope_answer` (tool = size / sector / website / ai), to
  funnel_events and Umami (Umami gets it on the next click).
- A/B test: version A (four questions, with the sector list) or B (three,
  no sector: NIS2 "Depends on your sector", its check offered), 50/50 from
  the visit id; `?ab=A|B` forces one. Every event of the visit carries it
  (`funnel_events.variant`). By the user: run it now and drive traffic,
  rather than wait for traffic first (~160 visits per version to see a
  doubling of the finish rate).
- Back office, Acquisition: "First page — answers, by version (A/B test)".
- `migration_d230_scope_answers_variant.sql`.

- Checked on dev (local check, both versions, "Change my answers" counts
  nothing twice; the Acquisition page renders; test rows removed) and the
  split over 10,000 random ids (5,094 / 4,906).
- **Deployed 2 Dec** (c60514f): the migration on production first
  (`docker exec -i supabase-db psql -U postgres -v ON_ERROR_STOP=1 -1`,
  then reload schema), then `deploy/update.sh`; app, admin and quiz
  healthy. A test visit on check.recosa.eu (`?ab=B&src=claude_test`)
  recorded check_landing and scope_answer(size), both B; removed after.

**D-230 follow-up, same day — a visit survives a lost address.** The user
tested: version A, F5, version B. Production showed the F5 came back with
no visit id (a new landing, new id → new version); not reproduced on
production or locally (reloads on step 1, after it, and after a server
restart all kept the visit). Made robust anyway (144d945): the browser keeps
the page's address in the tab's sessionStorage (no cookie, two hours at
most); a load with no step waits for it (at most 0.3 s, once) and carries
the same visit on — same id, same version, no second landing. A link to a
given check keeps the visit id. The step-1 questions answered travel in the
address (`a=`), so a reload no longer records an answer twice. Tested
locally on dev (bare address, ?check=gdpr, new tab, answer–reload–answer),
then **deployed** (update.sh, apps healthy); on production the bare address
carried the test visit on with one landing; test row removed.

### D-231 — Free checks: shorter time labels, and the real time measured, 2 Dec

By the user: the times on the page after step 1 look high and may frighten
visitors; their own runs take much less, even without knowing the topic.
The 18 Nov test runs agree (GDPR finished about a minute apart).

- **Labels:** GDPR and AI Act 1 minute (were 2), NIS2 2 minutes (was 3),
  website 30 seconds — on the free check, in the result emails
  (`funnel.CHECK_NAMES`) and on the app's free-check page, FR/NL too. A
  typical plan now adds up to about 2½ minutes.
- **Measured from now on:** `check_started` (tool) when a check's questions
  are first shown; with that check's `quiz_completed` in the same visit,
  the Acquisition page's "Time per check — measured" shows per check:
  opened, finished, median and middle half (from 4 finished), over 30 min
  left out. Correct the labels from it once real visitors have taken them.
- `migration_d231_check_started.sql`.
- Checked: i18n, locales, owner alerts and lifecycle view tests; locally on
  dev (labels, check_started 16:03:50 → quiz_completed 16:04:12, the page
  renders; test rows removed).
- **Deployed 2 Dec** (8881498): migration on production first, then
  `deploy/update.sh`; apps healthy; live, the labels show and opening the
  GDPR check recorded check_started (test row removed).
- **Same day, by the user:** "One at a time — each gives its own score,
  and you can skip any." under "Your free checks" when more than one check
  is listed (53504ac, deployed; seen live).
- **Umami updated the same day** (by hand, cloud.umami.is, nothing in git):
  - Funnel "Free check → trial" now check_landing → scope_answer →
    scope_completed → results_viewed → signup → email_confirmed →
    trial_started (was check_landing → quiz_completed → …).
  - New funnel "Inside a check": check_started → quiz_completed →
    results_viewed.
  - New funnels "Page 1 A/B: version A (with sector)" and "… version B (no
    sector)": check_landing filtered on variant = A / B, then scope_answer →
    scope_completed → results_viewed. Only step 1 is filtered: a visitor
    keeps one variant, so the later steps follow them.
  - New goals: "Answered a first question" (scope_answer), "Page 1
    finished" (scope_completed), "Check opened" (check_started), "Results
    reached" (results_viewed).
  - Umami only offers event properties it has already received; when this
    was set up, results_viewed had not yet arrived with a variant.

### D-232 — Monitors: a homepage link is flagged, not passed, 3 Dec

By the user, two strange marketing items in the admin queue:

- "NIS2 directive: EU urges member states to accelerate SME compliance —
  Cybersecurity SME", linked to a Politico article that gives 404 (flagged
  http_404). No such article or Commission statement could be found; the
  link is the headline turned into an address. Advice: reject.
- "EU ban on sexualised AI deepfakes kicks in — NOYB", linked to
  https://www.politico.eu/ and approved. The story is real (the AI Act ban
  agreed in May, applying 2 Dec), the link is the site's front page. The
  news search is told to leave the link empty rather than use a homepage;
  it did not, and the link check only tests that the page loads. Advice:
  replace the link with the Euronews article (19 May) or clear it.
- Source names like "Cybersecurity SME" and "NOYB" are the names of
  `search` sources (Mistral news search with a query), not the publisher:
  any outlet can appear under them.

- **Change:** `url_validation.is_homepage_url` — no path, or only a
  language segment (/en, /fr-be) or an index page, and no query string →
  `homepage_not_article`, flagged before any request. Shared by the
  regulatory, marketing and opportunities monitors; a flagged item still
  reaches the queue.
- `test_url_validation.py` (no network); opportunities monitor test passes.
- Note: the Supabase cloud project (mkdneyfskolgaeqvgudd) has no item after
  10 Nov; production is the self-hosted database behind api.recosa.eu.
- **Deployed 3 Dec** (1c62e38): `deploy/update.sh`; app, admin and quiz
  healthy; in the running image the Politico homepage returns
  `homepage_not_article`. The two items above are for the user to fix in
  the admin page.
- **Same day, by the user's go-ahead, on production:** the NIS2 item
  rejected; the deepfake item's link set to the Commission's 2 Dec
  announcement (Euronews of 19 May first, too old); then, being the same
  story as the regulatory item "EU ban on AI 'nudification' apps starts to
  apply" (EU AI Office, on the Pulse), taken off the Pulse
  (published_to_pulse false, still approved).

### D-233 — Marketing monitor: a story already in the regulatory feed is flagged, 3 Dec

By the user, after D-232's deepfake item: the same news was on the Pulse
twice, once per feed. The marketing monitor only looked for repeats among
its own items, by title; the two headlines share almost no words.

- **Monitor:** each run loads the regulatory items of the last 21 days (not
  rejected, at most 150; 61 on 3 Dec) and lists them, numbered, in the
  analysis prompt; the model answers `covered_by` with the number of the
  item reporting the same news ("same topic is not enough"). A
  near-identical title counts too (`dedup.covering_regulatory`). The find
  is saved with `marketing_updates.covered_by` = that item, still for
  review: it can still serve LinkedIn.
- **Back office:** the queue's Repeats column shows "📋 Regulatory: …" and
  the Repeats bulk reject includes them; the review pop-up warns "Already
  in the regulatory feed: … (approved, on the Compliance Pulse)".
- `migration_d233_marketing_covered_by.sql` (uuid, references
  regulatory_updates, on delete set null).
- Checked: `test_marketing_covered.py` (Mistral stubbed); the real Mistral
  call on 3 finds against production's 61 items: the deepfake find matched
  the AI Office item, the French blood bank and German NIS2 finds matched
  nothing. About 1,900 more input tokens per analysed find.
- **Deployed 3 Dec** (9a90b80): the migration on production first, schema
  reloaded, then `deploy/update.sh`; app, admin and quiz healthy;
  covered_by readable through the app's client.
- **Back-filled the same day** (`backfill_d233_covered_by.py`, dry run
  then `--write`, in the admin container): 37 marketing items not
  rejected, each against the regulatory items found within 21 days either
  side. 3 marked, the same 3 on both runs:
  - "Italy fines Meta $887 million…" (GDPR Enforcement) = "Italian DPA
    fines Meta EUR 805 million…" (EDPB); both on the Pulse.
  - "CNIL's 38 Simplified Sanctions…" (Data Protection News) = "La CNIL a
    prononcé 38 nouvelles sanctions…" (CNIL); both on the Pulse.
  - "EU ban on sexualised AI deepfakes kicks in" (NOYB) = the AI Office
    item; already off the Pulse.
- By the user: leave the Meta and CNIL marketing copies on the Pulse
  (LinkedIn posts may link to them).

### D-234 — Pulse and analytics check; one signup counted twice, 3 Dec

By the user: does the Compliance Pulse still make sense, and do Umami and
the back office's analytics agree?

**Pulse** (89 items, 65 regulatory, 24 marketing; the page shows them all):
no empty title or summary, no repeat. Fixed on production (link only):
- "EU telecoms bosses oppose ban on Chinese equipment suppliers": the link
  was an AFP code (`news-afp-20260915-5e6feb42`) → Euronews, 15 Sep.
- "France's Mistral AI ranks last…": afp.com/en → the Future of Life
  Institute's AI Safety Index, Summer 2026 (the report itself).
- "Interdire les réseaux sociaux aux moins de 15 ans…": afp.com/fr →
  Public Sénat, 22 Jul ("une loi impossible à appliquer ?").
- "Amendes RGPD 2026…": rgpdkit.fr answers 402, "deployment paused" (the
  site is down, not a paywall) → link removed.
Left for the user, on the Framer side:
- No "Read more" on "Canadian government detects…" and "European
  Commission warns EU Academy users…", though their links work and their
  rows differ in nothing from cards that have one (both from the "EU AI
  Act" search).
- /pulse/eu-lays-out-11-4-billion-… reproduces three paragraphs of AP's
  article verbatim, credited "Associate Press".
- Category tags show codes (EU_AI_ACT; once "EU AI Act"); two marketing
  items have none.
Also seen: the Meta marketing item has a slug whose page is a 404; nothing
links to it (no social post links to a Pulse page).

**Analytics**, since 16 Nov (when Umami events began, D-180), database /
Umami: check_landing 60/58, quiz_completed 10/10, results_viewed 1/1,
app_landing 8/7, scope_completed 12/9, scope_answer 4/8 (the 2 Dec test
rows were deleted from the database, not from Umami), signup 2/1.
- **The signup gap is a double count:** funnel_delivery recorded `signup`
  (source "confirmed") for each report emailed after the address is
  confirmed, so the Acquisition page's "Signups" said 3 for 2 accounts.
  Now `reports_sent`; `migration_d234_reports_sent.sql` adds the name to
  record_funnel_event and renames the rows already recorded.
- **Deployed 3 Dec** (45257fc): migration first (1 row renamed; signup 2,
  reports_sent 1), schema reloaded, then `deploy/update.sh`; apps healthy.

**Who gets the alerts** (by the user: "I seem to be the only one getting
them"). Correct, and not because of the country rule: `alert_matches`
already sends an EU-wide item to every country (a regulation in common is
still required). Alerts are per company (`clients`), and the only company
is the user's own (BE; GDPR, NIS2, EU AI Act: 15 alerts, 6 emailed). The
one other person, kompas-it.be, signed up from the free website check on
24 Nov, confirmed, signed in once that minute, and has no account, no
company and no workspace: no alert was ever created for them. Marketing
items are never emailed; regulatory ones only when "send email" is ticked
at approval. Also seen: the user's own account shows status "expired"
(trial ended 26 Nov).

**Onboarding emails** (by the user: did kompas-it.be get them?). No: the
lifecycle job works per account, and they had none — signed up 24 Nov, the
day before D-211 started the trial at sign-up; D-211's safety net waits
for a second login that never came. Their only email was the website
check report (24 Nov). `lifecycle_emails` was empty: no onboarding email
had ever been sent (the only other account is the admin's, left out).
- **By the user's go-ahead, 3 Dec:** their account opened and the trial
  started as D-211 would have, counted from sign-up (24 Nov 22:53 → 8 Dec
  22:53, Professional), recorded as by the admin. The job's dry run: day 8,
  onboarding/welcome ("runs for 14 days, until 8 December"), left to the
  hourly run: **sent 12:17 UTC** (the first lifecycle email ever recorded).
  The job's own timestamps are UTC; the Streamlit warnings around them in
  the log are local time, an hour ahead.

### D-235 — Umami no longer receives the free check's answers, 3 Dec

Found while answering a Search Console notice ("Alternate page with proper
canonical tag": one page, https://www.recosa.eu/?ref=speartip.eu — another
site's tagged link to the homepage, whose canonical is right; nothing to
fix). Umami's list of page addresses showed the free check's state: e.g.
`step=gdpr&v=e5JgSZZ8HB8J&…&scope=small.ict_services.yes.yes&site=kompas-it.be&ws=54.Amber.8.7.6`,
and `g=`/`q=` answers — the visitor's website, size, sector, answers, score
and visit id, against analytics.py's rule. Invitation codes (with testers'
names) too; the app's ?stop_emails= token would have been.

- `deploy/streamlit_umami.py` replaces the Dockerfile's inline tag
  (D-175): the tag now names `recosaUmamiClean` in `data-before-send`
  (Umami calls it with every payload; checked in the live tracker), which
  keeps only src, ref, check, step, signup, login and utm_* in the page
  address and the referrer, and drops the #fragment. Same domains.
- Checked: the function in a browser on real addresses from Umami (7
  cases, error payloads untouched); `test_streamlit_umami.py`.
- **Left to the user:** the addresses Umami already holds are not changed
  by this; deleting them is only possible in Umami (reset the website's
  data, or leave them).
- **Deployed 3 Dec** (62db353; the first build failed: `.dockerignore`
  keeps deploy/ out but for named files, so streamlit_umami.py is now
  named there too; the running apps were untouched). Apps healthy. Live
  on check.recosa.eu with
  `?src=claude_test&step=scope&site=leak-test.example&scope=…&g=…&v=TESTLEAK1234&code=…`:
  the page view and a test event (`claude_test_probe`, left in Umami) were
  sent with `url` …/?step=scope&src=claude_test and the referrer cleaned
  the same way. No funnel row to remove.

### D-236 — Onboarding: "Stuck somewhere?" instead of step_b for trials not started, 4 Dec

By the user, after a founder check-in email from another SaaS ("you signed
up but haven't really used it — lack of time, something missing, or
friction?"). Recosa already sends one such note on day 1 ("A quick
question": what for?) and one 21 days after the trial ends ("What stopped
you?"). This one asks what is in the way, in between.

- **Day 4, instead of step_b, when at most 1 of 5 setup steps is done**
  (the profile alone takes five minutes, so it still counts as not
  started). It takes step_b's slot (`onboarding.slots_sent`), so there is no
  extra email: step_c still follows on day 6, the 20-hour gap is unchanged,
  and it is never sent twice. Two or more steps done: step_b as before.
- Plain text from Fabrice (`PERSONAL_SENDER`), no footer, like the day-1
  note: the subject is "Stuck somewhere?" / "Ergens vastgelopen?" / "Un point
  de blocage ?". It gives four reasons (no time / where to start, which
  regulations / something missing / something didn't work), a 15-minute
  call to fill in the company profile together ("reply 'call'"), and the
  days left. Drafts: `docs/research/stuck_trial_email_drafts.md`.
- The back office's lifecycle view counts stuck as step_b's slot.
  `monitor_lifecycle.py` passes the step count and records the first
  pending step as its detail.
- **"Replied" flag** (the user, same day): replies land in Fabrice's
  inbox, so the system can't see them. `accounts.replied_at`
  (`migration_d236_replied.sql`) is set by hand from Back office →
  Lifecycle → an account → "Mark as replied" (the same button clears it).
  The table has a "Replied" column, and the account's history records when
  it was marked. First version: while it was set, the account got step_b
  instead of the stuck email.
- **"Replied" now pauses the nudges** (the user, same day: once someone
  replies, the flow should stop, but not the notices). While set, there are
  no onboarding emails after the welcome (personal, steps, stuck, wrap-up)
  and no drop-out nudges (missing, why). The trial-ending emails (day 10,
  day 13) and the "trial has ended", access and deletion notices still go,
  because they carry dates the owner needs. Clear the flag and the flow
  picks up from where the account is. The back office's "next planned"
  follows the same rules. **Deployed 4 Dec** (8c717a9): apps healthy; on
  the server the three lifecycle test files pass and the dry run found
  nothing due.
- **"Resume" instead of clearing** (the user, same day: the reply flag
  records something the owner did, so it stays once set).
  `accounts.resumed_at` (`migration_d236_resumed.sql`): the emails are
  paused while replied_at is newer than resumed_at (`onboarding.paused`,
  used by the job and the back office). The Lifecycle page offers "Mark as
  replied", then "Resume emails" while paused, then "Mark as replied again"
  (a new reply pauses again; it moves replied_at to the latest reply). The
  "Replied" column shows paused or resumed, and the history shows the
  latest of each. **Deployed 4 Dec** (ae4c3e2): migration on production
  (`psql -1`), schema reloaded, `deploy/update.sh`; apps healthy; on the
  server the three lifecycle test files pass and the dry run found nothing
  due.
- **Every reply kept** (the user, same day). `lifecycle_replies`
  (`migration_d236_reply_log.sql`, RLS on, service role only, deleted with
  the account; existing marks copied in) gets one row per "Mark as
  replied" and per "Resume emails", with who clicked when the session has a
  user id. `lifecycle_view.mark_reply` writes the row and the account's
  latest date; the email job still reads only those dates. The account
  history lists every mark in order. **Deployed 4 Dec** (3e10297):
  migration on production (no marks existed yet to copy), then
  `deploy/update.sh`; apps healthy; on the server the three lifecycle
  test files pass and the API reads the new table. **Deployed 4 Dec** (463b430): migration on production's
  database (`psql -1`), schema reloaded, then `deploy/update.sh`. App,
  admin and quiz are healthy; on the server `test_onboarding.py` passes,
  and the job's dry run found nothing due.
- Checked: `test_onboarding.py` (scheduling, all three languages),
  `test_lifecycle_view.py`, `test_lifecycle.py`, `test_email_language.py`.
- **Deployed 4 Dec** (645653b): `deploy/update.sh`, and app, admin and quiz
  are healthy. On the server, `test_onboarding.py` passes, and
  `monitor_lifecycle.py --dry-run` covered 2 accounts with nothing due in
  that run.

---

*End of record. Append at sprint close.*

*Revised 4 September 2026. **This file was not in git before this revision** —
D-12 to D-42 were lost as a result. Commit it.*

*Revised 18 September 2026 (S33 closed).* **This is the first revision
actually committed to `docs/SPRINT_LOG.md` in the `complai` repository.**
The 4 September revision above was maintained locally and diverged from the
copies previously committed at `SPRINT_LOG.md` and `scope/SPRINT_LOG.md`,
both of which were still frozen at the 4 September (S27-closed) text with
none of the S28–S30 or S33 history in them. Those two stale copies are
superseded by this file and should be treated as historical, not current.
