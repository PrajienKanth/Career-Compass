from app import app, db
from sqlalchemy import inspect, text

COLUMNS = {
    "user": {"reset_token": "VARCHAR(100)", "reset_token_expiration": "TIMESTAMP"},
    "profile": {
        "areas_of_interest": "TEXT", "career_objective": "TEXT",
        "extracurricular_activities": "TEXT", "certifications": "TEXT",
        "secondary_education": "VARCHAR(256)", "higher_education": "VARCHAR(256)",
        "languages_known": "TEXT", "twitter_url": "VARCHAR(128)",
        "instagram_url": "VARCHAR(128)", "profile_picture": "VARCHAR(256)",
    },
}

def migrate_database():
    """Add any missing columns (works on SQLite and PostgreSQL)."""
    with app.app_context():
        with db.engine.begin() as conn:
            inspector = inspect(conn)
            for table, columns in COLUMNS.items():
                existing = {c["name"] for c in inspector.get_columns(table)}
                for name, kind in columns.items():
                    if name not in existing:
                        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {name} {kind}'))
        print("Migration completed successfully.")

if __name__ == "__main__":
    migrate_database()
