"""create_suspense_payments

Revision ID: a034e5a319b6
Revises: 115889ce2f82
Create Date: 2026-10-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "a034e5a319b6"
down_revision: Union[str, None] = "115889ce2f82"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # New enum only — paymentmethod already exists
    suspensestatus = sa.Enum(
        "unmatched", "manually_mapped", name="suspensestatus"
    )
    suspensestatus.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "suspense_payments",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("estate_id", sa.UUID(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "method",
            postgresql.ENUM(
                "cash",
                "mpesa",
                "bank",
                "other",
                name="paymentmethod",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("reference", sa.String(length=100), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "unmatched",
                "manually_mapped",
                name="suspensestatus",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("mapped_to_house_id", sa.UUID(), nullable=True),
        sa.Column("mapped_to_charge_id", sa.UUID(), nullable=True),
        sa.Column("mapped_by_user_id", sa.UUID(), nullable=True),
        sa.Column("mapped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recorded_by_user_id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["estate_id"], ["estates.id"]),
        sa.ForeignKeyConstraint(["mapped_to_charge_id"], ["charges.id"]),
        sa.ForeignKeyConstraint(["mapped_to_house_id"], ["houses.id"]),
        sa.ForeignKeyConstraint(["mapped_by_user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["recorded_by_user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_suspense_payments_estate_id",
        "suspense_payments",
        ["estate_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_suspense_payments_estate_id", table_name="suspense_payments")
    op.drop_table("suspense_payments")
    sa.Enum(name="suspensestatus").drop(op.get_bind(), checkfirst=True)