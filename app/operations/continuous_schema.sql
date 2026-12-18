-- Additive deployment migration; no access from browser/API roles.
CREATE SCHEMA IF NOT EXISTS ashley_continuous;
REVOKE ALL ON SCHEMA ashley_continuous FROM PUBLIC, anon, authenticated, service_role;
CREATE TABLE IF NOT EXISTS ashley_continuous.episodes (
    uid BIGINT NOT NULL CHECK(uid > 0), id TEXT PRIMARY KEY,
    subject TEXT NOT NULL, relation TEXT NOT NULL, object TEXT NOT NULL, created DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS ashley_continuous.jobs (
    uid BIGINT NOT NULL CHECK(uid > 0), id TEXT PRIMARY KEY,
    payload TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('queued','done','failed')),
    result TEXT, created DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS ashley_continuous.watches (
    uid BIGINT NOT NULL CHECK(uid > 0), id TEXT PRIMARY KEY,
    metric TEXT NOT NULL, threshold DOUBLE PRECISION NOT NULL, active INTEGER NOT NULL DEFAULT 0 CHECK(active IN (0,1))
);
CREATE TABLE IF NOT EXISTS ashley_continuous.alerts (
    uid BIGINT NOT NULL CHECK(uid > 0), id TEXT PRIMARY KEY,
    watch TEXT NOT NULL, value DOUBLE PRECISION NOT NULL, created DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS ashley_continuous.decisions (
    uid BIGINT NOT NULL CHECK(uid > 0), id TEXT PRIMARY KEY,
    action TEXT NOT NULL, outcome TEXT NOT NULL, created DOUBLE PRECISION NOT NULL
);
CREATE TABLE IF NOT EXISTS ashley_continuous.milestones (
    id TEXT PRIMARY KEY, owner_id TEXT NOT NULL, label TEXT NOT NULL,
    event_date TEXT, sensitivity TEXT NOT NULL CHECK(sensitivity IN ('personal','sensitive')),
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS continuous_episodes_owner ON ashley_continuous.episodes(uid,created DESC);
CREATE INDEX IF NOT EXISTS continuous_jobs_owner ON ashley_continuous.jobs(uid,status);
CREATE INDEX IF NOT EXISTS continuous_jobs_pending ON ashley_continuous.jobs(created) WHERE status='queued';
CREATE INDEX IF NOT EXISTS continuous_watches_owner ON ashley_continuous.watches(uid,metric);
CREATE INDEX IF NOT EXISTS continuous_alerts_owner ON ashley_continuous.alerts(uid,created DESC);
CREATE INDEX IF NOT EXISTS continuous_decisions_owner ON ashley_continuous.decisions(uid,created DESC);
CREATE INDEX IF NOT EXISTS continuous_milestones_owner ON ashley_continuous.milestones(owner_id,created_at DESC);
ALTER TABLE ashley_continuous.episodes ENABLE ROW LEVEL SECURITY;
ALTER TABLE ashley_continuous.jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE ashley_continuous.watches ENABLE ROW LEVEL SECURITY;
ALTER TABLE ashley_continuous.alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE ashley_continuous.decisions ENABLE ROW LEVEL SECURITY;
ALTER TABLE ashley_continuous.milestones ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON ALL TABLES IN SCHEMA ashley_continuous FROM PUBLIC, anon, authenticated, service_role;
