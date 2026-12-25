"""No customer table. A conversation keeps only a short label, such as a first name or an order number."""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index(op.f("ix_conversations_customer_id"), table_name="conversations")
    op.drop_constraint(op.f("fk_conversations_customer_id_customers"), "conversations", type_="foreignkey")
    op.drop_column("conversations", "customer_id")
    op.drop_table("customers")  # it was never filled


def downgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("contact_masked", sa.String(40), nullable=True),
        sa.Column("is_demo", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_customers")),
    )
    op.execute("grant select, insert, update, delete on customers to astro_app")
    op.add_column("conversations", sa.Column("customer_id", sa.UUID(), nullable=True))
    op.create_foreign_key(op.f("fk_conversations_customer_id_customers"), "conversations", "customers", ["customer_id"], ["id"], ondelete="SET NULL")
    op.create_index(op.f("ix_conversations_customer_id"), "conversations", ["customer_id"])
