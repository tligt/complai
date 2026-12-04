-- D-236 — "resume": restart the lifecycle emails after a reply (4 Dec 2026)
--
-- replied_at stays once set: it records something the owner did. To restart
-- the paused emails, the back office sets resumed_at (Lifecycle → an account
-- → "Resume emails"). Paused = replied_at is set and newer than resumed_at;
-- a later reply ("Mark as replied" again) pauses them again.
--
-- Run once (psql -1, ON_ERROR_STOP), then NOTIFY pgrst, 'reload schema'.

ALTER TABLE accounts ADD COLUMN IF NOT EXISTS resumed_at timestamptz;
