CREATE TABLE IF NOT EXISTS leaderboard_entries (
  name TEXT PRIMARY KEY,
  score INTEGER NOT NULL CHECK (score >= 0),
  created_at INTEGER NOT NULL,
  updated_at INTEGER NOT NULL,
  games_played INTEGER NOT NULL DEFAULT 1,
  last_ip_hash TEXT,
  last_ua_hash TEXT
);

CREATE TABLE IF NOT EXISTS score_submissions (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  score INTEGER NOT NULL CHECK (score >= 0),
  created_at INTEGER NOT NULL,
  ip_hash TEXT,
  ua_hash TEXT,
  fingerprint TEXT
);

CREATE INDEX IF NOT EXISTS idx_score_submissions_created_at
  ON score_submissions (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_score_submissions_name_score
  ON score_submissions (name, score, created_at DESC);

CREATE TABLE IF NOT EXISTS submission_rate_limits (
  bucket_key TEXT PRIMARY KEY,
  bucket_start INTEGER NOT NULL,
  request_count INTEGER NOT NULL DEFAULT 0
);