"""add wallet link to goal transfer

Revision ID: 7acb1b0b8d0e
Revises: b97a8b7f3c1e
Create Date: 2024-04-19 01:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7acb1b0b8d0e'
down_revision = 'b97a8b7f3c1e'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('goal_transfer', schema=None) as batch_op:
        batch_op.add_column(sa.Column('wallet_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            batch_op.f('fk_goal_transfer_wallet_id_wallet'),
            'wallet',
            ['wallet_id'],
            ['id']
        )


def downgrade():
    with op.batch_alter_table('goal_transfer', schema=None) as batch_op:
        batch_op.drop_constraint(batch_op.f('fk_goal_transfer_wallet_id_wallet'), type_='foreignkey')
        batch_op.drop_column('wallet_id')
