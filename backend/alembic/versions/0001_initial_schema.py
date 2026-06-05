"""initial schema

Revision ID: 0001
Revises:
Create Date: 2024-01-01 00:00:00
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "grid_agents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("substation_id", sa.String(64), nullable=False),
        sa.Column("location_lat", sa.Float(), nullable=True),
        sa.Column("location_lon", sa.Float(), nullable=True),
        sa.Column("capacity_kw", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_grid_agents_substation_id", "grid_agents", ["substation_id"])
    op.create_index("ix_grid_agents_type_status", "grid_agents", ["agent_type", "status"])

    op.create_table(
        "energy_auctions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("substation_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=True),
        sa.Column("spot_price_eur_kwh", sa.Float(), nullable=False),
        sa.Column("total_supply_kw", sa.Float(), nullable=True),
        sa.Column("total_demand_kw", sa.Float(), nullable=True),
        sa.Column("cleared_volume_kw", sa.Float(), nullable=True),
        sa.Column("cleared_price_eur_kwh", sa.Float(), nullable=True),
        sa.Column("opens_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_energy_auctions_substation_id", "energy_auctions", ["substation_id"])
    op.create_index(
        "ix_energy_auctions_substation_opens",
        "energy_auctions",
        ["substation_id", "opens_at"],
    )

    op.create_table(
        "energy_bids",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("auction_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("direction", sa.String(4), nullable=False),
        sa.Column("quantity_kw", sa.Float(), nullable=False),
        sa.Column("limit_price_eur_kwh", sa.Float(), nullable=False),
        sa.Column("filled_kw", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["auction_id"], ["energy_auctions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["agent_id"], ["grid_agents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_energy_bids_auction_direction", "energy_bids", ["auction_id", "direction"]
    )

    op.create_table(
        "energy_readings",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("agent_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("power_kw", sa.Float(), nullable=False),
        sa.Column("voltage_v", sa.Float(), nullable=True),
        sa.Column("frequency_hz", sa.Float(), nullable=True),
        sa.Column("soc_pct", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(["agent_id"], ["grid_agents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_energy_readings_timestamp", "energy_readings", ["timestamp"])
    op.create_index(
        "ix_energy_readings_agent_ts", "energy_readings", ["agent_id", "timestamp"]
    )


def downgrade() -> None:
    op.drop_table("energy_readings")
    op.drop_table("energy_bids")
    op.drop_table("energy_auctions")
    op.drop_table("grid_agents")
