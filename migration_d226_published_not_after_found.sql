-- D-226, 30 Nov: a monitored item's publication date is never after the day
-- it was found. The CNPD (LU) feed gives a workshop's event date as its
-- pubDate: "Data Protection Basics: Artificial Intelligence" was found on
-- 28 Nov and read "published 15 Dec". The monitors now store such a date as
-- unknown (monitor.published_at_for); this clears the rows already stored
-- and lets the database refuse any that come another way.
--
-- regulatory_updates: found = detected_at. marketing_updates: found =
-- created_at. Compared by day (UTC): CNIL stamps its items 12:00 on the day,
-- often after a morning run found them. A null published_at stays allowed.

BEGIN;

UPDATE regulatory_updates
   SET published_at = NULL
 WHERE (published_at AT TIME ZONE 'UTC')::date > (detected_at AT TIME ZONE 'UTC')::date;

UPDATE marketing_updates
   SET published_at = NULL
 WHERE (published_at AT TIME ZONE 'UTC')::date > (created_at AT TIME ZONE 'UTC')::date;

ALTER TABLE regulatory_updates
  DROP CONSTRAINT IF EXISTS regulatory_updates_published_not_after_found,
  ADD  CONSTRAINT regulatory_updates_published_not_after_found
       CHECK (published_at IS NULL OR detected_at IS NULL OR (published_at AT TIME ZONE 'UTC')::date <= (detected_at AT TIME ZONE 'UTC')::date);

ALTER TABLE marketing_updates
  DROP CONSTRAINT IF EXISTS marketing_updates_published_not_after_found,
  ADD  CONSTRAINT marketing_updates_published_not_after_found
       CHECK (published_at IS NULL OR created_at IS NULL OR (published_at AT TIME ZONE 'UTC')::date <= (created_at AT TIME ZONE 'UTC')::date);

COMMIT;
