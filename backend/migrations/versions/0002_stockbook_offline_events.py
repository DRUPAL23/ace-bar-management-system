"""Add idempotency and source timestamps for offline stock movements."""
from alembic import op
import sqlalchemy as sa

revision = "0002_stockbook_offline"
down_revision = "0001_sprint0_core"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("inventory_movements", sa.Column("client_event_id", sa.String(length=36), nullable=True))
    op.add_column("inventory_movements", sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("uq_inventory_movements_client_event_id", "inventory_movements", ["client_event_id"], unique=True)
    op.execute("UPDATE inventory_movements SET occurred_at = created_at WHERE occurred_at IS NULL")

def downgrade():
    op.drop_index("uq_inventory_movements_client_event_id", table_name="inventory_movements")
    op.drop_column("inventory_movements", "occurred_at")
    op.drop_column("inventory_movements", "client_event_id")
