-- Phase B upgrade for EXISTING databases (PostgreSQL or SQLite).
-- New databases get all of this automatically from db.create_all().
-- db.create_all() never alters existing tables, so run this once.
-- Back up your database first.

-- 1. Remove duplicate saved courses (keeps the oldest row per user/course)
DELETE FROM user_course
WHERE id NOT IN (
    SELECT MIN(id) FROM user_course GROUP BY user_id, course_id
);

-- 2. Prevent duplicates from now on
CREATE UNIQUE INDEX IF NOT EXISTS uq_user_course
    ON user_course (user_id, course_id);

-- 3. Indexes for per-user lookups
CREATE INDEX IF NOT EXISTS ix_user_course_user_id        ON user_course (user_id);
CREATE INDEX IF NOT EXISTS ix_code_submission_user_id    ON code_submission (user_id);
CREATE INDEX IF NOT EXISTS ix_code_submission_user_problem ON code_submission (user_id, problem_id);
CREATE INDEX IF NOT EXISTS ix_aptitude_result_user_id    ON aptitude_result (user_id);
CREATE INDEX IF NOT EXISTS ix_chat_history_user_id       ON chat_history (user_id);
