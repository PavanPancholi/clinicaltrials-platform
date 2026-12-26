import os

# Must be set before anything imports app.config.
os.environ.update(
    CTIP_ENVIRONMENT="test",
    CTIP_DATABASE_URL=os.environ.get(
        "CTIP_TEST_DATABASE_URL", "postgresql+psycopg://ctip:ctip@localhost:5432/ctip_test"
    ),
    CTIP_REDIS_URL=os.environ.get("CTIP_TEST_REDIS_URL", "redis://localhost:6379/15"),
)
