"""add wallet link to goal transfer"""
from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = '7acb1b0b8d0e'
down_revision = '6f8e9d3b7c8a'
branch_labels = None
depends_on = None


def _has_column(bind, table_name: str, column_name: str) -> bool:
    dialect = bind.dialect.name
    if dialect == 'sqlite':
        result = bind.exec_driver_sql(f"PRAGMA table_info({table_name})").fetchall()
        return any(row[1] == column_name for row in result)
    inspector = sa.inspect(bind)
    return column_name in [col['name'] for col in inspector.get_columns(table_name)]


def upgrade():
    bind = op.get_bind()

    if not _has_column(bind, 'goal_transfer', 'wallet_id'):
        with op.batch_alter_table('goal_transfer', schema=None) as batch_op:
            batch_op.add_column(sa.Column('wallet_id', sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                'fk_goal_transfer_wallet_id_wallet',
                'wallet',
                ['wallet_id'],
                ['id'],
                ondelete='SET NULL'
            )


def downgrade():
    bind = op.get_bind()

    if _has_column(bind, 'goal_transfer', 'wallet_id'):
        with op.batch_alter_table('goal_transfer', schema=None) as batch_op:
            batch_op.drop_constraint('fk_goal_transfer_wallet_id_wallet', type_='foreignkey')
            batch_op.drop_column('wallet_id')
