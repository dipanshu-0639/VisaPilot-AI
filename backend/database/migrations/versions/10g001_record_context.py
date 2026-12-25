"""Add nullable trip context. Existing records keep unknown context."""
from alembic import op
import sqlalchemy as sa

revision = "10g001"
down_revision = "10b001"
branch_labels = depends_on = None
tables = ("documents","readiness_reports","generated_forms")


def upgrade():
    for table in tables:
        for name, typ in (("trip_destination",sa.String(64)),("trip_arrival",sa.Date()),
                          ("trip_departure",sa.Date()),("source_mode",sa.String(16)),
                          ("operation_id",sa.Uuid())):
            op.add_column(table,sa.Column(name,typ,nullable=True))


def downgrade():
    for table in tables:
        for name in ("trip_destination","trip_arrival","trip_departure","source_mode","operation_id"):
            op.drop_column(table,name)
