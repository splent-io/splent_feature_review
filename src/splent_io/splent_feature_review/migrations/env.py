"""Alembic migration environment for splent_feature_review."""

from splent_io.splent_feature_review import models  # noqa
from splent_framework.migrations.feature_env import run_feature_migrations

FEATURE_NAME = "splent_feature_review"
FEATURE_TABLES = {"review"}

run_feature_migrations(FEATURE_NAME, FEATURE_TABLES)
