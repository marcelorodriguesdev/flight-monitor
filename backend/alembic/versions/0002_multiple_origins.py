"""multiple origins per route

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("routes") as batch:
        batch.add_column(
            sa.Column("extra_origins", sa.JSON(), nullable=False, server_default=sa.text("'[]'"))
        )
    with op.batch_alter_table("offers") as batch:
        batch.add_column(sa.Column("origin", sa.String(length=3), nullable=True))
    op.execute(
        "UPDATE offers SET origin = (SELECT origin FROM routes WHERE routes.id = offers.route_id)"
    )


def downgrade() -> None:
    with op.batch_alter_table("offers") as batch:
        batch.drop_column("origin")
    with op.batch_alter_table("routes") as batch:
        batch.drop_column("extra_origins")
