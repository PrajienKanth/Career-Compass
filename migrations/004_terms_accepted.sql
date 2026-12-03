-- Phase C5: record when the user accepted the Terms / Privacy Policy.
ALTER TABLE "user" ADD COLUMN terms_accepted_at TIMESTAMP NULL;
