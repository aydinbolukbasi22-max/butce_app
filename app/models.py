from app import db
from flask_login import UserMixin
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

# === Kullanıcı ===
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

# === Cüzdan ===
class Wallet(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    name = db.Column(db.String(50), nullable=False)
    balance = db.Column(db.Float, default=0.0)
    currency = db.Column(db.String(10), default='TRY')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    transactions = db.relationship(
        'Transaction', backref='wallet', lazy=True, cascade='all, delete'
    )

# === İşlem (Gelir/Gider) ===
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))
    type = db.Column(db.String(10), nullable=False)  # "Gelir" / "Gider"
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    note = db.Column(db.String(255))

# === Hedef ===
class Goal(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    name = db.Column(db.String(50), nullable=False)
    target_amount = db.Column(db.Float, nullable=False)
    current_amount = db.Column(db.Float, default=0.0, nullable=False)

    transfers = db.relationship(
        'GoalTransfer', backref='goal', cascade='all, delete-orphan', lazy=True
    )
    rules = db.relationship(
        'GoalRule', backref='goal', cascade='all, delete-orphan', lazy=True
    )


class GoalRule(db.Model):
    __tablename__ = 'goal_rule'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    source_type = db.Column(db.String(10), nullable=False, default='Gelir')
    percentage = db.Column(db.Float, nullable=False)
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))
    note = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    wallet = db.relationship('Wallet', lazy=True)

    __table_args__ = (
        db.CheckConstraint(
            'percentage >= 0 AND percentage <= 100',
            name='ck_goal_rule_percentage'
        ),
        {'extend_existing': True},
    )

# === Hedef Aktarımları ===
class GoalTransfer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    note = db.Column(db.String(255))
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))

    wallet = db.relationship('Wallet', lazy=True)

# === Silinen Hedef Arşivi ===
class GoalArchive(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    original_id = db.Column(db.Integer)
    name = db.Column(db.String(50))
    target_amount = db.Column(db.Float)
    current_amount = db.Column(db.Float)
    deleted_at = db.Column(db.DateTime, default=datetime.utcnow)


# === Yatırım Varlıkları ===
class InvestmentAsset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    symbol = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(50))
    currency = db.Column(db.String(10), default='TRY')
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    positions = db.relationship(
        'InvestmentPosition',
        backref='asset',
        cascade='all, delete-orphan',
        lazy=True
    )
    prices = db.relationship(
        'InvestmentPrice',
        backref='asset',
        cascade='all, delete-orphan',
        lazy='dynamic'
    )

    __table_args__ = (
        db.UniqueConstraint('user_id', 'symbol', name='uq_asset_user_symbol'),
    )

    def latest_price_value(self):
        latest = self.prices.order_by(InvestmentPrice.recorded_at.desc()).first()
        return latest.price if latest else None


# === Yatırım Pozisyonları ===
class InvestmentPosition(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    asset_id = db.Column(db.Integer, db.ForeignKey('investment_asset.id'), nullable=False)
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))
    quantity = db.Column(db.Float, default=0.0, nullable=False)
    average_price = db.Column(db.Float, default=0.0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    wallet = db.relationship('Wallet', lazy=True)
    transactions = db.relationship(
        'InvestmentTransaction',
        backref='position',
        cascade='all, delete-orphan',
        lazy=True
    )


# === Yatırım İşlemleri ===
class InvestmentTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    position_id = db.Column(db.Integer, db.ForeignKey('investment_position.id'), nullable=False)
    action = db.Column(db.String(10), nullable=False)  # BUY / SELL
    quantity = db.Column(db.Float, nullable=False)
    price = db.Column(db.Float, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    executed_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    note = db.Column(db.String(255))


# === Fiyat Güncellemeleri ===
class InvestmentPrice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey('investment_asset.id'), nullable=False)
    price = db.Column(db.Float, nullable=False)
    source = db.Column(db.String(120))
    recorded_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
