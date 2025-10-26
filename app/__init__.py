from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from werkzeug.middleware.proxy_fix import ProxyFix
import os

# === Uzantılar ===
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()

# === Flask Uygulaması ===


class PrefixMiddleware:
    def __init__(self, app, prefix):
        self.app = app
        self.prefix = (prefix or '').rstrip('/')

    def __call__(self, environ, start_response):
        prefix = self.prefix
        path = environ.get('PATH_INFO', '')
        if prefix and path.startswith(prefix):
            environ['SCRIPT_NAME'] = prefix
            environ['PATH_INFO'] = path[len(prefix):] or '/'
        return self.app(environ, start_response)


def create_app():
    url_prefix = os.environ.get('URL_PREFIX', '') or ''
    normalized_prefix = url_prefix.rstrip('/') if url_prefix else ''
    static_url_path = f"{normalized_prefix}/static" if normalized_prefix else '/static'

    app = Flask(__name__, static_url_path=static_url_path)

    # Güvenlik anahtarı ve veritabanı ayarları
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'super_secret_key')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bütçe.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['URL_PREFIX'] = normalized_prefix
    app.config.update(
        APPLICATION_ROOT=(normalized_prefix or '/'),
        SESSION_COOKIE_PATH=(normalized_prefix or '/'),
        PREFERRED_URL_SCHEME='http',
    )

    # Uzantıları başlat
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = "Bu sayfaya erişmek için giriş yapmalısınız."

    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)
    if normalized_prefix:
        app.wsgi_app = PrefixMiddleware(app.wsgi_app, normalized_prefix)

    # Blueprint’leri kaydet
    from app.routes import main
    from app.auth import auth_bp
    app.register_blueprint(main)
    app.register_blueprint(auth_bp)

    return app

# === Kullanıcı Yükleyici ===
@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))
