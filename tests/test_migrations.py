from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.core.config import settings


def test_ngo_migration_preserves_phase_two(tmp_path, monkeypatch):
    url = f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"
    monkeypatch.setattr(settings, "database_url", url)
    config = Config()
    config.set_main_option("script_location", "alembic")
    previous = "8f12e0bc385b"
    command.upgrade(config, previous)
    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO users (id, name, email, hashed_password, role)
                VALUES (1, 'Donor', 'donor@example.org', 'unused', 'donor')
            """))
            conn.execute(text("""
                INSERT INTO donations (id, donor_id, title, quantity, unit, food_type,
                    prepared_at, expires_at, pickup_address, status, created_at, updated_at)
                VALUES (1, 1, 'Rice', 5, 'kg', 'vegetarian', CURRENT_TIMESTAMP,
                    '2035-01-01', 'Main Street', 'available', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """))
            conn.execute(text("""
                INSERT INTO donation_audits (donation_id, actor_id, new_status, created_at)
                VALUES (1, 1, 'available', CURRENT_TIMESTAMP)
            """))

        tables = {"ngo_profiles", "ngo_requirements"}
        command.upgrade(config, "ab357fa061cc")
        assert tables <= set(inspect(engine).get_table_names())
        command.upgrade(config, "c497f6ab02de")
        assert "donation_matches" in inspect(engine).get_table_names()
        volunteer_tables = {"volunteer_profiles", "volunteer_assignments"}
        command.upgrade(config, "head")
        assert volunteer_tables <= set(inspect(engine).get_table_names())
        command.downgrade(config, "c497f6ab02de")
        assert volunteer_tables.isdisjoint(inspect(engine).get_table_names())
        assert "donation_matches" in inspect(engine).get_table_names()
        command.downgrade(config, "ab357fa061cc")
        assert "donation_matches" not in inspect(engine).get_table_names()
        command.downgrade(config, previous)
        assert tables.isdisjoint(inspect(engine).get_table_names())
        with engine.connect() as conn:
            assert conn.execute(text("""
                SELECT u.name, d.title, a.new_status FROM users u
                JOIN donations d ON d.donor_id = u.id
                JOIN donation_audits a ON a.donation_id = d.id
            """)).one() == ("Donor", "Rice", "available")
    finally:
        engine.dispose()
