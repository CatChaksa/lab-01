migrate:
	uv run alembic upgrade head

reset:
	uv run alembic downgrade base
	uv run alembic upgrade head