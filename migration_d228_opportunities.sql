-- D-228, 1 Dec 2026: an opportunities monitor — events, summits, awards,
-- competitions, open calls and programmes in AI and compliance/RegTech that
-- RECOSA could attend, apply to or enter. Weekly (monitor_opportunities.py),
-- reviewed on the back office Monitoring page, tab "Opportunities".
--
-- opportunities: one row per event/award/call. Its deadline drives the
-- "closing soon" lines of the owner's daily email (review_queue_email.py).
-- status: new → interested → applied, or dismissed; url_flagged when the
-- link failed its check (as the other queues).
--
-- monitoring_sources and monitor_runs accept monitor_type 'opportunities';
-- the starter search sources are added once (by name). Short, concrete
-- queries: the long ones listing many organisations came back empty from
-- the search agent (tested on dev, 1 Dec).
--
-- Run once (psql -v ON_ERROR_STOP=1 -1), then NOTIFY pgrst, 'reload schema'.
-- Idempotent.

CREATE TABLE IF NOT EXISTS public.opportunities (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind             text NOT NULL DEFAULT 'event'
                     CHECK (kind IN ('event', 'award', 'competition', 'call', 'programme')),
    name             text NOT NULL CHECK (char_length(name) <= 500),
    organiser        text,
    starts_on        date,
    ends_on          date,
    deadline         date,
    location         text,
    cost             text,
    url              text CHECK (url IS NULL OR char_length(url) <= 2048),
    summary          text,
    relevance_reason text,
    startup_eligible boolean,
    source           text,
    status           text NOT NULL DEFAULT 'new'
                     CHECK (status IN ('new', 'interested', 'applied', 'dismissed', 'url_flagged')),
    url_check_reason text,
    notes            text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

-- The same link twice is the same opportunity.
CREATE UNIQUE INDEX IF NOT EXISTS opportunities_url_unique
    ON public.opportunities (lower(url)) WHERE url IS NOT NULL AND url <> '';
CREATE INDEX IF NOT EXISTS opportunities_deadline_idx
    ON public.opportunities (deadline);

-- Back office and jobs only (service role), like the other monitoring tables.
ALTER TABLE public.opportunities ENABLE ROW LEVEL SECURITY;

ALTER TABLE public.monitoring_sources
    DROP CONSTRAINT IF EXISTS monitoring_sources_monitor_type_check,
    ADD  CONSTRAINT monitoring_sources_monitor_type_check
         CHECK (monitor_type IN ('regulatory', 'marketing', 'opportunities'));

ALTER TABLE public.monitor_runs
    DROP CONSTRAINT IF EXISTS monitor_runs_monitor_type_check,
    ADD  CONSTRAINT monitor_runs_monitor_type_check
         CHECK (monitor_type IN ('regulatory', 'marketing', 'audit', 'opportunities'));

INSERT INTO public.monitoring_sources
    (name, fetch_type, monitor_type, category, query, regulations, countries,
     filter_keywords, active)
SELECT s.name, 'search', 'opportunities', s.category, s.query,
       ARRAY[]::text[], s.countries, ARRAY[]::text[], true
FROM (VALUES
    ('EU Commission — AI events and summits', 'Event', ARRAY['EU'],
     'EU AI Office and Apply AI strategy events, webinars and info days in the coming months (Apply AI Summit, AI Pact webinars, AI-BOOST challenges, AI Factories info days).'),
    ('EU calls and programmes for AI SMEs', 'Call', ARRAY['EU'],
     'Open calls, grants, compute access, accelerators and support programmes for AI startups and SMEs in the EU: AI Boost (aiboost-project.eu), AI Factories, GenAI4EU, EIC Accelerator, Digital Europe Programme, European Digital Innovation Hubs (EDIH), AI-on-demand platform, Funding & Tenders portal.'),
    ('AI startup awards and competitions (Europe)', 'Award', ARRAY['EU'],
     'Awards, prizes, pitch competitions and challenges open to European artificial intelligence startups and scale-ups.'),
    ('RegTech, privacy-tech and compliance awards', 'Award', ARRAY['EU'],
     'Awards, competitions and innovation challenges for RegTech, privacy-tech, GDPR, cybersecurity (NIS2) or AI governance compliance startups in Europe.'),
    ('Compliance and privacy conferences', 'Event', ARRAY['EU'],
     'Upcoming European conferences and summits on GDPR, NIS2, the EU AI Act, AI governance and data protection compliance (e.g. IAPP Europe, CPDP, Privacy Symposium, AI Act implementation events).'),
    ('Belgium — AI and startup events, awards, calls', 'Event', ARRAY['BE'],
     'Upcoming artificial intelligence and startup events, awards and calls in Belgium (Brussels, Flanders, Wallonia).'),
    ('France and Luxembourg — AI and RegTech startup opportunities', 'Event', ARRAY['FR', 'LU'],
     'AI, RegTech and compliance startup events, awards, competitions and calls in France and Luxembourg: Bpifrance, France 2030, VivaTech challenges, Luxinnovation, LHoFT, Nexus Luxembourg, ICT Spring.'),
    ('Major European tech events with startup programmes', 'Event', ARRAY['EU'],
     'Major European tech events that offer startup exhibition spots, pitch competitions or free or subsidised startup booths: VivaTech, Web Summit, Slush, TechBBQ, The Next Web, Tech.eu summits, AI-focused startup days.')
) AS s(name, category, countries, query)
WHERE NOT EXISTS (
    SELECT 1 FROM public.monitoring_sources m
    WHERE m.name = s.name AND m.monitor_type = 'opportunities'
);
