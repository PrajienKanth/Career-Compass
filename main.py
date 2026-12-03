import os

from app import app, IS_PRODUCTION

if __name__ == '__main__':
    # Local development only. In production run: gunicorn app:app
    app.run(
        host=os.environ.get('HOST', '127.0.0.1'),
        port=int(os.environ.get('PORT', '5000')),
        debug=(not IS_PRODUCTION and os.environ.get('FLASK_DEBUG') == '1')
    )
