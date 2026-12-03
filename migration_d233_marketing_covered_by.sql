-- D-233 — a marketing find that is already in the regulatory feed (3 Dec 2026)
--
-- The marketing monitor sets covered_by to the regulatory item that reports
-- the same news; the back office shows it, so the story is not published to
-- the Compliance Pulse twice. Cleared if that regulatory item is deleted.
--
-- Run once (psql -1, ON_ERROR_STOP), then NOTIFY pgrst, 'reload schema'.

ALTER TABLE public.marketing_updates
    ADD COLUMN IF NOT EXISTS covered_by uuid
        REFERENCES public.regulatory_updates(id) ON DELETE SET NULL;
