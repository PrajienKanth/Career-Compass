-- Upgrade for EXISTING databases (PostgreSQL or SQLite). Back up first.
-- New databases get these columns automatically from db.create_all().

ALTER TABLE "user" ADD COLUMN session_version INTEGER NOT NULL DEFAULT 0;
ALTER TABLE "user" ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT FALSE;

-- OPTIONAL: treat every account that existed before this change as
-- verified (otherwise they only see a "please verify" banner and can
-- verify from the Account page). Uncomment if you want this:
-- UPDATE "user" SET email_verified = TRUE;
