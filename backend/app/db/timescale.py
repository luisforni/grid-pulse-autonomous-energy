"""TimescaleDB hypertable bootstrap and helpers."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection


async def create_hypertables(conn: AsyncConnection) -> None:
    """Convert time-series tables to TimescaleDB hypertables after initial migration."""
    await conn.execute(
        text(
            """
            SELECT create_hypertable(
                'energy_readings',
                'timestamp',
                if_not_exists => TRUE,
                chunk_time_interval => INTERVAL '1 hour'
            );
            """
        )
    )
    # Compress chunks older than 7 days
    await conn.execute(
        text(
            """
            ALTER TABLE energy_readings SET (
                timescaledb.compress,
                timescaledb.compress_segmentby = 'agent_id'
            );
            """
        )
    )
    await conn.execute(
        text(
            """
            SELECT add_compression_policy(
                'energy_readings',
                INTERVAL '7 days',
                if_not_exists => TRUE
            );
            """
        )
    )
