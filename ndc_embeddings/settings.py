"""Project settings for ndc_embeddings Kedro project."""

from pathlib import Path

# Kedro project settings
PACKAGE_NAME = "ndc_embeddings"
PROJECT_NAME = "ndc_embeddings"
PROJECT_VERSION = "0.1.0"

# Directory paths
CONF_SOURCE = "conf"
DATA_FOLDER = Path.cwd() / "data"

# Pipeline settings
DISABLE_HOOKS_FOR_PLUGINS = ("kedro-viz",)

# Context settings
SESSION_STORE_CLASS = "kedro.framework.session.store.BaseSessionStore"
SESSION_STORE_ARGS = {}

# Hooks to register
from ndc_embeddings.hooks import PipelineFactoryHooks

HOOKS = (PipelineFactoryHooks(),)

