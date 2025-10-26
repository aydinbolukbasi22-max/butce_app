"""extend collaboration, notifications and api tables"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '6f8e9d3b7c8a'
down_revision = '2d7b4c6f1a2b'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    def has_table(name: str) -> bool:
        dialect = bind.dialect.name
        if dialect == 'sqlite':
            result = bind.exec_driver_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name = :name",
                {"name": name},
            ).fetchone()
            return result is not None
        inspector = sa.inspect(bind)
        return name in inspector.get_table_names()

    if not has_table('notification_preference'):
        op.create_table(
            'notification_preference',
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('email_enabled', sa.Boolean(), server_default=sa.true(), nullable=False),
            sa.Column('sms_enabled', sa.Boolean(), server_default=sa.false(), nullable=False),
            sa.Column('push_enabled', sa.Boolean(), server_default=sa.true(), nullable=False),
            sa.Column('budget_threshold', sa.Float(), server_default='0.8', nullable=False),
            sa.Column('goal_reminders_enabled', sa.Boolean(), server_default=sa.true(), nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['user.id']),
            sa.PrimaryKeyConstraint('user_id')
        )

    if not has_table('notification'):
        op.create_table(
            'notification',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('title', sa.String(length=120), nullable=False),
            sa.Column('message', sa.Text(), nullable=False),
            sa.Column('level', sa.String(length=20), server_default='info', nullable=False),
            sa.Column('dedupe_key', sa.String(length=120), nullable=True),
            sa.Column('is_read', sa.Boolean(), server_default=sa.false(), nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['user.id']),
            sa.PrimaryKeyConstraint('id')
        )

    if not has_table('linked_account'):
        op.create_table(
            'linked_account',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('provider', sa.String(length=50), nullable=False),
            sa.Column('account_name', sa.String(length=120), nullable=False),
            sa.Column('account_number', sa.String(length=64), nullable=True),
            sa.Column('currency', sa.String(length=10), server_default='TRY', nullable=False),
            sa.Column('last_sync_at', sa.DateTime(), nullable=True),
            sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['user.id']),
            sa.PrimaryKeyConstraint('id')
        )

    if not has_table('linked_transaction'):
        op.create_table(
            'linked_transaction',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('account_id', sa.Integer(), nullable=False),
            sa.Column('external_id', sa.String(length=120), nullable=True),
            sa.Column('type', sa.String(length=20), nullable=False),
            sa.Column('category', sa.String(length=50), nullable=True),
            sa.Column('amount', sa.Float(), nullable=False),
            sa.Column('currency', sa.String(length=10), server_default='TRY', nullable=False),
            sa.Column('occurred_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.Column('description', sa.String(length=255), nullable=True),
            sa.Column('status', sa.String(length=20), server_default='imported', nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(['account_id'], ['linked_account.id']),
            sa.PrimaryKeyConstraint('id')
        )

    if not has_table('user_security_setting'):
        op.create_table(
            'user_security_setting',
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('totp_secret', sa.String(length=64), nullable=True),
            sa.Column('is_totp_enabled', sa.Boolean(), server_default=sa.false(), nullable=False),
            sa.Column('backup_codes', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['user.id']),
            sa.PrimaryKeyConstraint('user_id')
        )

    if not has_table('shared_access'):
        op.create_table(
            'shared_access',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('owner_id', sa.Integer(), nullable=False),
            sa.Column('member_id', sa.Integer(), nullable=False),
            sa.Column('role', sa.String(length=20), server_default='goruntule', nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(['member_id'], ['user.id']),
            sa.ForeignKeyConstraint(['owner_id'], ['user.id']),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('owner_id', 'member_id', name='uq_shared_access_owner_member')
        )

    if not has_table('api_token'):
        op.create_table(
            'api_token',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), nullable=False),
            sa.Column('name', sa.String(length=120), nullable=False),
            sa.Column('token_hash', sa.String(length=255), nullable=False),
            sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
            sa.Column('last_used_at', sa.DateTime(), nullable=True),
            sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
            sa.ForeignKeyConstraint(['user_id'], ['user.id']),
            sa.PrimaryKeyConstraint('id')
        )


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    for name in (
        'api_token',
        'shared_access',
        'user_security_setting',
        'linked_transaction',
        'linked_account',
        'notification',
        'notification_preference',
    ):
        if name in existing:
            op.drop_table(name)
