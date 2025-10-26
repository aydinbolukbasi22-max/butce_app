"""add automation tables

Revision ID: 2d7b4c6f1a2b
Revises: b97a8b7f3c1e
Create Date: 2024-04-19 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '2d7b4c6f1a2b'
down_revision = 'b97a8b7f3c1e'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'goal_rule',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('goal_id', sa.Integer(), nullable=False),
        sa.Column('source_type', sa.String(length=10), server_default='Gelir', nullable=False),
        sa.Column('percentage', sa.Float(), nullable=False),
        sa.Column('wallet_id', sa.Integer(), nullable=True),
        sa.Column('note', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['goal_id'], ['goal.id'], ),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.ForeignKeyConstraint(['wallet_id'], ['wallet.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint('percentage >= 0 and percentage <= 100', name='ck_goal_rule_percentage')
    )

    op.create_table(
        'goal_archive',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('original_id', sa.Integer(), nullable=True),
        sa.Column('name', sa.String(length=50), nullable=True),
        sa.Column('target_amount', sa.Float(), nullable=True),
        sa.Column('current_amount', sa.Float(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table(
        'portfolio_snapshot',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('total_cost', sa.Float(), nullable=False),
        sa.Column('total_value', sa.Float(), nullable=False),
        sa.Column('realized_gain', sa.Float(), server_default='0', nullable=False),
        sa.Column('unrealized_gain', sa.Float(), server_default='0', nullable=False),
        sa.Column('base_currency', sa.String(length=10), server_default='TRY', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table(
        'recurring_transaction',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('wallet_id', sa.Integer(), nullable=True),
        sa.Column('type', sa.String(length=10), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('amount', sa.Float(), nullable=False),
        sa.Column('frequency', sa.String(length=20), nullable=False),
        sa.Column('next_run', sa.DateTime(), nullable=False),
        sa.Column('end_date', sa.DateTime(), nullable=True),
        sa.Column('note', sa.String(length=255), nullable=True),
        sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('last_generated', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.ForeignKeyConstraint(['wallet_id'], ['wallet.id'], ),
        sa.PrimaryKeyConstraint('id')
    )

    op.create_table(
        'category_budget',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('category', sa.String(length=50), nullable=False),
        sa.Column('period', sa.String(length=20), server_default='aylik', nullable=False),
        sa.Column('limit_amount', sa.Float(), nullable=False),
        sa.Column('currency', sa.String(length=10), server_default='TRY', nullable=False),
        sa.Column('warning_threshold', sa.Float(), server_default='0.8', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('is_active', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'category', 'period', name='uq_budget_user_category_period')
    )

    op.create_table(
        'exchange_rate',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('base_currency', sa.String(length=10), nullable=False),
        sa.Column('quote_currency', sa.String(length=10), nullable=False),
        sa.Column('rate', sa.Float(), nullable=False),
        sa.Column('fetched_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('base_currency', 'quote_currency', name='uq_exchange_rate_pair')
    )

    op.create_table(
        'user_preference',
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('base_currency', sa.String(length=10), server_default='TRY', nullable=False),
        sa.Column('timezone', sa.String(length=64), server_default='Europe/Istanbul', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ),
        sa.PrimaryKeyConstraint('user_id')
    )


def downgrade():
    op.drop_table('user_preference')
    op.drop_table('exchange_rate')
    op.drop_table('category_budget')
    op.drop_table('recurring_transaction')
    op.drop_table('portfolio_snapshot')
    op.drop_table('goal_archive')
    op.drop_table('goal_rule')
