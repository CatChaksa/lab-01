import asyncio
import pytest
from alembic import command
from alembic.config import Config

MIGR_TEST_DSN = "postgresql+asyncpg://postgres:1q2w3e4r@localhost:5432/seed_lab_migr_test"


@pytest.mark.migrations
def test_migrations_on_clean_db():
    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", MIGR_TEST_DSN)

    command.upgrade(cfg, "head")
    command.check(cfg)