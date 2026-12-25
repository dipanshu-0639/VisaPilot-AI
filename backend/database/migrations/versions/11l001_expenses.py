"""Per-application travel expenses."""

import sqlalchemy as sa
from alembic import op

revision = "11l001"
down_revision = "11j001"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "trip_expenses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "application_id",
            sa.Uuid(),
            sa.ForeignKey("visa_applications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
    )
    op.create_index(
        "ix_trip_expenses_application_id", "trip_expenses", ["application_id"]
    )


def downgrade():
    op.drop_table("trip_expenses")
