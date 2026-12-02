-- D-231 — how long each free check really takes (2 Dec 2026)
--
-- record_funnel_event accepts one more event name: check_started (tool = the
-- check), recorded when a check's questions are first shown. With the
-- check's quiz_completed in the same visit, the back office shows the real
-- time per check. Same function otherwise (D-230).
--
-- Run once (psql -1, ON_ERROR_STOP), then NOTIFY pgrst, 'reload schema'.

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
                       'scope_answer', 'check_started');
$function$;
