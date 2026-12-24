import os
import json
import logging
import secrets

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix
from flask_login import LoginManager
from flask_wtf import CSRFProtect

logging.basicConfig(level=logging.INFO)

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Create the app
app = Flask(__name__)
def load_secret_key():
    """Use SESSION_SECRET, or else a random key saved in the instance folder."""
    if os.environ.get("SESSION_SECRET"):
        return os.environ["SESSION_SECRET"]
    os.makedirs(app.instance_path, exist_ok=True)
    path = os.path.join(app.instance_path, "secret_key")
    try:
        with open(path, "x") as f:
            f.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    with open(path) as f:
        return f.read()

app.secret_key = load_secret_key()
app.jinja_env.filters["fromjson"] = json.loads
app.config["WTF_CSRF_TIME_LIMIT"] = None  # token lasts as long as the session
csrf = CSRFProtect(app)


@app.context_processor
def inject_avatar():
    """photo_file: the signed-in user's profile photo name, or "" if none."""
    from flask_login import current_user
    photo = ""
    if current_user.is_authenticated and current_user.profile:
        name = current_user.profile.profile_picture or ""
        if name and "/" not in name and name != "default_profile.jpg":
            photo = name
    return {"photo_file": photo}
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if os.environ.get("RENDER"):  # Render sets this variable; the site is served over https
    app.config["SESSION_COOKIE_SECURE"] = True
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)  # needed for url_for to generate with https

# Configure the database
def normalise_database_url(url):
    """Name the installed PostgreSQL driver (psycopg2) in the URL.

    Hosts such as Render give postgres:// or postgresql://. Without a driver name
    SQLAlchemy picks its own default, which may not be the one installed.
    """
    for prefix in ("postgres://", "postgresql://"):
        if url and url.startswith(prefix):
            return "postgresql+psycopg2://" + url[len(prefix):]
    return url or "sqlite:///career_compass.db"


app.config["SQLALCHEMY_DATABASE_URI"] = normalise_database_url(os.environ.get("DATABASE_URL"))
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize the app with the extension
db.init_app(app)

# Set up login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

with app.app_context():
    # Import the models here
    import models  # noqa: F401  (registers the tables)
    from routes import configure_routes
    
    # Create database tables
    db.create_all()
    from data_loader import load_data
    load_data()
    
    # Configure routes
    configure_routes(app)

    from models import User
    
    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))
