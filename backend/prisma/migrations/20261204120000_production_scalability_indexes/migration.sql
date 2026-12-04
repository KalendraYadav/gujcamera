-- NETRAVA Production Scalability & Schema Consistency Migration
-- Safe for existing populated databases: does NOT delete duplicate rows automatically.
-- For zero-downtime live deployment on multi-million-row tables, operators may run
-- equivalent CREATE INDEX CONCURRENTLY statements prior to marking migration applied.

CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- 1. Geography GiST expression index matching CamerasService.findNearbyCameras ST_DWithin(::geography)
CREATE INDEX IF NOT EXISTS "idx_cameras_geog_gist"
  ON "cameras" USING GIST ((ST_SetSRID(ST_MakePoint("long"::double precision, "lat"::double precision), 4326)::geography));

-- 2. Time-window & stream URL indexes
CREATE INDEX IF NOT EXISTS "camera_streams_url_or_handle_idx" ON "camera_streams" ("url_or_handle");
CREATE INDEX IF NOT EXISTS "vehicle_sightings_ts_idx" ON "vehicle_sightings" ("ts");
CREATE INDEX IF NOT EXISTS "alerts_ts_idx" ON "alerts" ("ts");
CREATE INDEX IF NOT EXISTS "audit_logs_ts_idx" ON "audit_logs" ("ts");

-- 3. Trigram GIN index for fast PostgreSQL fuzzy plate candidate retrieval
CREATE INDEX IF NOT EXISTS "vehicle_sightings_plate_trgm_idx"
  ON "vehicle_sightings" USING GIN ("plate_normalized" gin_trgm_ops);

-- 4. Guarded uniqueness constraint on (source_sighting_id, watchlist_entry_id)
DO $$
BEGIN
  IF EXISTS (
    SELECT 1
    FROM "alerts"
    GROUP BY "source_sighting_id", "watchlist_entry_id"
    HAVING COUNT(*) > 1
  ) THEN
    RAISE EXCEPTION 'Duplicate (source_sighting_id, watchlist_entry_id) rows exist in alerts. Reconcile duplicates manually before creating unique index.';
  END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS "alerts_source_sighting_id_watchlist_entry_id_key"
  ON "alerts" ("source_sighting_id", "watchlist_entry_id");
