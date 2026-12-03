-- Phase C4: last login timestamp (used for the "welcome back" email).
-- New tables (password_reset_otp, email_verify_otp) are created
-- automatically by db.create_all(); only this column needs a migration.
-- SQLite / PostgreSQL:
ALTER TABLE "user" ADD COLUMN last_login_at TIMESTAMP NULL;
