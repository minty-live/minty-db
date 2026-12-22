-- 2026-12-22 (the user): ui_event - page events (page_view, page_leave) and errors (error_shown,
-- js_error from the browsers via minty-accounts-api's POST /api/v1/ui-events; api_error and
-- job_error written by each service) - for a database already recorded at 0001 (minty-db v0.39).
-- Read by minty-admin; kept 90 days (pages) / 180 days (errors) by received_at.
--
-- The baseline is minty_db/schema/01_schema_rebased.sql (its last section), so a fresh build already
-- has it:
--
--     python -m minty_db patch minty_db/schema/patches/2026-12-22_ui_event.sql           # dry run
--     python -m minty_db patch minty_db/schema/patches/2026-12-22_ui_event.sql --apply
--
-- Additive: old code never reads it. Apply it BEFORE any API that writes it. Not re-runnable: a
-- second run stops at the guard. The way back is its _down.sql.

DO $$ BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.tables
             WHERE table_schema = current_schema() AND table_name = 'ui_event') THEN
    RAISE EXCEPTION 'ui_event is already in this schema';
  END IF;
END $$;

CREATE TABLE ui_event (
  id              UUID               NOT NULL DEFAULT gen_random_uuid(),
  client_event_id UUID               NOT NULL,
  occurred_at     TIMESTAMPTZ        NOT NULL,
  received_at     TIMESTAMPTZ        NOT NULL DEFAULT now(),
  app             VARCHAR(16)        NOT NULL,
  service         VARCHAR(24)        NULL,
  module_code     module_code        NULL,
  user_id         UUID               NULL,
  entity_id       UUID               NULL,
  session_id      UUID               NULL,
  anonymous_id    UUID               NULL,
  request_id      UUID               NULL,
  event_type      VARCHAR(16)        NOT NULL,
  screen          VARCHAR(120)       NULL,
  from_screen     VARCHAR(120)       NULL,
  duration_ms     INTEGER            NULL,
  error_code      VARCHAR(64)        NULL,
  error_class     VARCHAR(80)        NULL,
  error_location  VARCHAR(160)       NULL,
  stack_hash      VARCHAR(16)        NULL,
  error_message   VARCHAR(300)       NULL,
  endpoint        VARCHAR(120)       NULL,
  http_method     VARCHAR(8)         NULL,
  http_status     SMALLINT           NULL,
  job_name        VARCHAR(48)        NULL,
  device          VARCHAR(8)         NULL,
  app_version     VARCHAR(32)        NULL,
  entity_role     entity_role        NULL,
  xero_connected  BOOLEAN            NULL,
  plan_phase      subscription_phase NULL,
  props           JSONB              NULL,
  is_internal     BOOLEAN            NOT NULL DEFAULT false,
  CONSTRAINT ui_event_pkey PRIMARY KEY (id),
  CONSTRAINT uq_uie_client_event UNIQUE (client_event_id),
  CONSTRAINT fk_uie_user   FOREIGN KEY (user_id)   REFERENCES "user" (id)   ON DELETE SET NULL,
  CONSTRAINT fk_uie_entity FOREIGN KEY (entity_id) REFERENCES entities (id) ON DELETE CASCADE,
  CONSTRAINT ck_uie_app      CHECK (app IN ('petty_cash','payment_request','minty_web','onboarding','www','api')),
  CONSTRAINT ck_uie_type     CHECK (event_type IN ('page_view','page_leave','error_shown','js_error','api_error','job_error')),
  CONSTRAINT ck_uie_device   CHECK (device IS NULL OR device IN ('desktop','tablet','mobile')),
  CONSTRAINT ck_uie_duration CHECK (duration_ms IS NULL OR duration_ms BETWEEN 0 AND 3600000),
  CONSTRAINT ck_uie_props    CHECK (props IS NULL OR (jsonb_typeof(props) = 'object' AND pg_column_size(props) <= 1024)),
  CONSTRAINT ck_uie_shape CHECK (
       (event_type = 'page_view'   AND screen IS NOT NULL AND session_id IS NOT NULL AND duration_ms IS NOT NULL)
    OR (event_type = 'page_leave'  AND screen IS NOT NULL AND session_id IS NOT NULL AND duration_ms IS NOT NULL)
    OR (event_type = 'error_shown' AND screen IS NOT NULL AND session_id IS NOT NULL AND error_code IS NOT NULL)
    OR (event_type = 'js_error'    AND screen IS NOT NULL AND session_id IS NOT NULL AND error_class IS NOT NULL AND stack_hash IS NOT NULL)
    OR (event_type = 'api_error'   AND app = 'api' AND service IS NOT NULL AND endpoint IS NOT NULL AND http_status IS NOT NULL)
    OR (event_type = 'job_error'   AND app = 'api' AND service IS NOT NULL AND job_name IS NOT NULL AND error_class IS NOT NULL)
  )
);
CREATE INDEX idx_uie_type_time    ON ui_event (event_type, occurred_at DESC);
CREATE INDEX idx_uie_screen_time  ON ui_event (screen, occurred_at DESC) WHERE screen IS NOT NULL;
CREATE INDEX idx_uie_error_time   ON ui_event (stack_hash, occurred_at DESC) WHERE stack_hash IS NOT NULL;
CREATE INDEX idx_uie_code_time    ON ui_event (error_code, occurred_at DESC) WHERE error_code IS NOT NULL;
CREATE INDEX idx_uie_request      ON ui_event (request_id) WHERE request_id IS NOT NULL;
CREATE INDEX idx_uie_session      ON ui_event (session_id, occurred_at) WHERE session_id IS NOT NULL;
CREATE INDEX idx_uie_anon         ON ui_event (anonymous_id, occurred_at) WHERE anonymous_id IS NOT NULL;
CREATE INDEX idx_uie_entity_time  ON ui_event (entity_id, occurred_at DESC) WHERE entity_id IS NOT NULL;
CREATE INDEX idx_uie_received     ON ui_event (received_at);

SELECT count(*) AS ui_event_indexes FROM pg_indexes
 WHERE schemaname = current_schema() AND tablename = 'ui_event';
