-- D-228, 1 Dec 2026 (same day, second part): pages read directly by the
-- opportunities monitor (fetch_type 'scrape'). The search agent came back
-- empty for the Commission's own events on both production runs, and gave
-- AI-BOOST's closed AI Challenge Competition a made-up deadline. Read
-- directly, the pages give the real list:
--   * the Commission's events calendar (digital-strategy): every upcoming
--     DG CONNECT event with its full date — the Apply AI and AI Pact
--     webinars appear there too ("Product Cybersecurity: Making CRA a
--     Reality", 11 Dec, was missed by every search);
--   * the AI Pact events page: says when new webinars are announced;
--   * AI-BOOST's news: where its calls and challenges are announced.
-- The Apply AI webinars page is not added: its dates have no year, and the
-- model put past webinars in 2027.
--
-- Run once (psql -v ON_ERROR_STOP=1 -1). Idempotent (by url).

INSERT INTO public.monitoring_sources
    (name, url, fetch_type, monitor_type, category, regulations, countries,
     filter_keywords, active)
SELECT s.name, s.url, 'scrape', 'opportunities', s.category,
       ARRAY[]::text[], ARRAY['EU'], ARRAY[]::text[], true
FROM (VALUES
    ('EU Commission — events calendar (page)', 'https://digital-strategy.ec.europa.eu/en/events', 'Event'),
    ('EU AI Office — AI Pact events (page)', 'https://digital-strategy.ec.europa.eu/en/policies/ai-pact-events', 'Event'),
    ('AI-BOOST — news and calls (page)', 'https://aiboost-project.eu/latest-news/', 'Call')
) AS s(name, url, category)
WHERE NOT EXISTS (
    SELECT 1 FROM public.monitoring_sources m
    WHERE m.url = s.url AND m.monitor_type = 'opportunities'
);
