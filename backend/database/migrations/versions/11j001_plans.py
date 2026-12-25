"""One editable plan per application."""

import sqlalchemy as sa
from alembic import op

revision = "11j001"
down_revision = "10g001"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "trip_plans",
        sa.Column(
            "application_id",
            sa.Uuid(),
            sa.ForeignKey("visa_applications.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
    )


def downgrade():
    op.drop_table("trip_plans")
