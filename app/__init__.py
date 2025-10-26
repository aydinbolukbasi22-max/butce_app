from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
import os

# === Uzantılar ===
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()

# === Flask Uygulaması ===
def create_app():
    app = Flask(__name__)

    # Güvenlik anahtarı ve veritabanı ayarları
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'super_secret_key')
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bütçe.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['ENABLE_PWA'] = os.getenv('ENABLE_PWA', '0') == '1'

    # Uzantıları başlat
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    login_manager.login_view = 'auth.login'
    login_manager.login_message = "Bu sayfaya erişmek için giriş yapmalısınız."

    # Blueprint’leri kaydet
    from app.routes import main
    from app.auth import auth_bp
    app.register_blueprint(main)
    app.register_blueprint(auth_bp, url_prefix='/auth')

    @app.context_processor
    def inject_feature_flags():
        return {
            'enable_pwa': app.config.get('ENABLE_PWA', False),
        }

    return app

# === Kullanıcı Yükleyici ===
@login_manager.user_loader
def load_user(user_id):
    from app.models import User
    return User.query.get(int(user_id))
