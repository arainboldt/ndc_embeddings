"""Entry point for running the Kedro project."""

import sys
from pathlib import Path

# Add project root to path
project_path = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(project_path))

from kedro.framework.cli import main as kedro_main


def main():
    """Entry point for running Kedro commands."""
    kedro_main()


if __name__ == "__main__":
    main()

