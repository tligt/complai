-- D-236 — "replied": the owner answered one of Fabrice's personal emails (4 Dec 2026)
--
-- Replies land in Fabrice's inbox, so the system can't see them. Marked by
-- hand in the back office (Lifecycle → an account → "Mark as replied"); while
-- it is set, the onboarding emails after the welcome and the drop-out nudges
-- (missing, why) pause; trial-ending and access/deletion notices still go.
-- NULL = not marked.
--
-- Run once (psql -1, ON_ERROR_STOP), then NOTIFY pgrst, 'reload schema'.

ALTER TABLE accounts ADD COLUMN IF NOT EXISTS replied_at timestamptz;
