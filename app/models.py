from app import db
from flask_login import UserMixin
from datetime import datetime, timedelta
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

# === Hedef Aktarımları ===
class GoalTransfer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    note = db.Column(db.String(255))
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))

    wallet = db.relationship('Wallet', lazy=True)


class GoalRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    source_type = db.Column(db.String(10), default='Gelir', nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))
    note = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    goal = db.relationship('Goal', lazy=True)
    wallet = db.relationship('Wallet', lazy=True)

    __table_args__ = (
        db.CheckConstraint('percentage >= 0 and percentage <= 100', name='ck_goal_rule_percentage'),
    )


class GoalRule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    goal_id = db.Column(db.Integer, db.ForeignKey('goal.id'), nullable=False)
    source_type = db.Column(db.String(10), default='Gelir', nullable=False)
    percentage = db.Column(db.Float, nullable=False)
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))
    note = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    goal = db.relationship('Goal', lazy=True)
    wallet = db.relationship('Wallet', lazy=True)

    __table_args__ = (
        db.CheckConstraint('percentage >= 0 and percentage <= 100', name='ck_goal_rule_percentage'),
    )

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


class PortfolioSnapshot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    total_cost = db.Column(db.Float, nullable=False)
    total_value = db.Column(db.Float, nullable=False)
    realized_gain = db.Column(db.Float, default=0.0, nullable=False)
    unrealized_gain = db.Column(db.Float, default=0.0, nullable=False)
    base_currency = db.Column(db.String(10), default='TRY', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class RecurringTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    wallet_id = db.Column(db.Integer, db.ForeignKey('wallet.id'))
    type = db.Column(db.String(10), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    frequency = db.Column(db.String(20), nullable=False)
    next_run = db.Column(db.DateTime, nullable=False)
    end_date = db.Column(db.DateTime)
    note = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_generated = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    wallet = db.relationship('Wallet', lazy=True)

    def schedule_next(self):
        if not self.frequency:
            return
        base_date = self.next_run or datetime.utcnow()
        if self.frequency == 'gunluk':
            self.next_run = base_date + timedelta(days=1)
        elif self.frequency == 'haftalik':
            self.next_run = base_date + timedelta(weeks=1)
        elif self.frequency == 'iki_haftalik':
            self.next_run = base_date + timedelta(weeks=2)
        elif self.frequency == 'aylik':
            month = base_date.month + 1
            year = base_date.year + (month - 1) // 12
            month = ((month - 1) % 12) + 1
            day = min(base_date.day, 28)
            self.next_run = base_date.replace(year=year, month=month, day=day)
        elif self.frequency == 'yillik':
            try:
                self.next_run = base_date.replace(year=base_date.year + 1)
            except ValueError:
                self.next_run = base_date + timedelta(days=365)
        else:
            self.next_run = base_date + timedelta(days=30)

        if self.end_date and self.next_run and self.next_run > self.end_date:
            self.is_active = False


class CategoryBudget(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    period = db.Column(db.String(20), default='aylik', nullable=False)
    limit_amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), default='TRY', nullable=False)
    warning_threshold = db.Column(db.Float, default=0.8, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'category', 'period', name='uq_budget_user_category_period'),
    )


class ExchangeRate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    base_currency = db.Column(db.String(10), nullable=False)
    quote_currency = db.Column(db.String(10), nullable=False)
    rate = db.Column(db.Float, nullable=False)
    fetched_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('base_currency', 'quote_currency', name='uq_exchange_rate_pair'),
    )


class UserPreference(db.Model):
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    base_currency = db.Column(db.String(10), default='TRY', nullable=False)
    timezone = db.Column(db.String(64), default='Europe/Istanbul', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship('User', backref=db.backref('preference', uselist=False))


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    message = db.Column(db.Text, nullable=False)
    level = db.Column(db.String(20), default='info', nullable=False)
    dedupe_key = db.Column(db.String(120))
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship('User', backref=db.backref('notifications', lazy='dynamic'))


class NotificationPreference(db.Model):
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    email_enabled = db.Column(db.Boolean, default=True, nullable=False)
    sms_enabled = db.Column(db.Boolean, default=False, nullable=False)
    push_enabled = db.Column(db.Boolean, default=True, nullable=False)
    budget_threshold = db.Column(db.Float, default=0.8, nullable=False)
    goal_reminders_enabled = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship('User', backref=db.backref('notification_preference', uselist=False))


class LinkedAccount(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    provider = db.Column(db.String(50), nullable=False)
    account_name = db.Column(db.String(120), nullable=False)
    account_number = db.Column(db.String(64))
    currency = db.Column(db.String(10), default='TRY', nullable=False)
    last_sync_at = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    user = db.relationship('User', backref=db.backref('linked_accounts', lazy='dynamic'))


class LinkedTransaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(db.Integer, db.ForeignKey('linked_account.id'), nullable=False)
    external_id = db.Column(db.String(120))
    type = db.Column(db.String(20), nullable=False)
    category = db.Column(db.String(50))
    amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(10), default='TRY', nullable=False)
    occurred_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    description = db.Column(db.String(255))
    status = db.Column(db.String(20), default='imported', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    account = db.relationship('LinkedAccount', backref=db.backref('transactions', lazy='dynamic'))


class UserSecuritySetting(db.Model):
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    totp_secret = db.Column(db.String(64))
    is_totp_enabled = db.Column(db.Boolean, default=False, nullable=False)
    backup_codes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = db.relationship('User', backref=db.backref('security_setting', uselist=False))


class SharedAccess(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    member_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    role = db.Column(db.String(20), default='goruntule', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    owner = db.relationship('User', foreign_keys=[owner_id], backref=db.backref('shares_out', lazy='dynamic'))
    member = db.relationship('User', foreign_keys=[member_id], backref=db.backref('shares_in', lazy='dynamic'))

    __table_args__ = (
        db.UniqueConstraint('owner_id', 'member_id', name='uq_shared_access_owner_member'),
    )


class ApiToken(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    token_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    last_used_at = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    user = db.relationship('User', backref=db.backref('api_tokens', lazy='dynamic'))

    def verify_token(self, raw_token: str) -> bool:
        return check_password_hash(self.token_hash, raw_token)
