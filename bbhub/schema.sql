-- FHSU Blackboard Support Hub database
-- Running "flask --app bbhub init-db" deletes all data and rebuilds these tables.
-- In SQL, two dashes (--) start a comment, like # in Python.

-- Delete old tables so we start fresh. questions is dropped before users
-- because it points to the users table.
DROP TABLE IF EXISTS questions;
DROP TABLE IF EXISTS status_snapshots;
DROP TABLE IF EXISTS release_notes;
DROP TABLE IF EXISTS important_dates;
DROP TABLE IF EXISTS users;

-- Login accounts. role decides what each person can do.
CREATE TABLE users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,  -- unique number, assigned automatically
  username TEXT UNIQUE NOT NULL,         -- required, no duplicates
  password TEXT NOT NULL,                -- a hash of the password, never the real one
  role TEXT NOT NULL DEFAULT 'user'      -- new sign-ups are regular users
    CHECK (role IN ('admin', 'user'))    -- only these two roles are allowed
);

-- FHSU Blackboard dates the admin posts (course creation, opening, deletion, updates, ...)
CREATE TABLE important_dates (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,
  category TEXT NOT NULL
    CHECK (category IN ('Course Creation', 'Course Opening', 'Course Deletion', 'Blackboard Update', 'Enrollment Update', 'Other')),
  starts_at TEXT NOT NULL,               -- Central Time, saved like '2027-04-01 17:00' so it sorts correctly
  description TEXT,                      -- optional plain-language details
  created TIMESTAMP NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Blackboard release features and what FHSU decided to do with them
CREATE TABLE release_notes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  title TEXT NOT NULL,                   -- release number and feature name
  release_date TEXT NOT NULL,            -- like '2026-11-12'
  summary TEXT,                          -- short faculty-friendly summary
  decision TEXT NOT NULL DEFAULT 'Under Review'
    CHECK (decision IN ('On', 'Off', 'Under Review')),
  created TIMESTAMP NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Questions users submit through the Ask a Question form
CREATE TABLE questions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL,              -- who asked it
  subject TEXT NOT NULL,
  body TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Open'
    CHECK (status IN ('Open', 'Answered')),
  answer TEXT,                           -- empty until the admin answers
  created TIMESTAMP NOT NULL DEFAULT (datetime('now', 'localtime')),
  -- If a user is deleted, their questions are deleted too.
  FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);

-- Saved Blackboard Status API results, one row per component per check.
-- The newest rows are the "last known status" fallback; older rows give uptime history.
CREATE TABLE status_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  component_id TEXT NOT NULL,            -- the API's unique id, e.g. '5phdkkhqhvk1'
  component_name TEXT NOT NULL,          -- display name, e.g. 'Blackboard - SaaS (US)'
  status TEXT NOT NULL,                  -- API value: operational, degraded_performance, partial_outage, major_outage, under_maintenance
  checked_at TIMESTAMP NOT NULL DEFAULT (datetime('now', 'localtime'))
);
