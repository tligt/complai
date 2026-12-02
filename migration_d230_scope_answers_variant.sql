-- D-230 — the free check's first page: each answer counted, and an A/B test (2 Dec 2026)
--
-- 1. funnel_events.variant: which version of the first page the visit saw
--    ('A' with the sector list, 'B' without). Null for everything else.
-- 2. record_funnel_event takes it, and one new event name: scope_answer
--    (tool = the question answered: size, sector, website, ai), recorded once
--    per question per visit, the first time it is answered.
--
-- Run once (psql -1, ON_ERROR_STOP), then NOTIFY pgrst, 'reload schema'.

ALTER TABLE funnel_events ADD COLUMN IF NOT EXISTS variant text;

-- One function, as in D-201: drop the five-argument version first.
DROP FUNCTION IF EXISTS public.record_funnel_event(text, text, text, jsonb, text);

CREATE OR REPLACE FUNCTION public.record_funnel_event(
    p_event text, p_tool text DEFAULT NULL, p_source text DEFAULT NULL,
    p_utm jsonb DEFAULT NULL, p_visit text DEFAULT NULL, p_variant text DEFAULT NULL)
 RETURNS void
 LANGUAGE sql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
    INSERT INTO funnel_events (event, tool, source, utm, visit, variant)
    SELECT left(p_event, 40), left(p_tool, 40), left(p_source, 60),
           (SELECT nullif(jsonb_object_agg(key, left(value #>> '{}', 80)), '{}'::jsonb)
              FROM jsonb_each(CASE WHEN jsonb_typeof(p_utm) = 'object' THEN p_utm ELSE '{}'::jsonb END)
             WHERE key IN ('utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term')
               AND jsonb_typeof(value) = 'string'),
           CASE WHEN p_visit ~ '^[A-Za-z0-9_-]{8,32}$' THEN p_visit END,
           CASE WHEN p_variant IN ('A', 'B') THEN p_variant END
     WHERE p_event IN ('quiz_completed', 'app_landing', 'signup', 'trial_started',
                       'check_landing', 'scope_completed', 'results_viewed', 'invite_redeemed',
                       'scope_answer');
$function$;

REVOKE ALL ON FUNCTION public.record_funnel_event(text, text, text, jsonb, text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.record_funnel_event(text, text, text, jsonb, text, text)
    TO anon, authenticated, service_role;
