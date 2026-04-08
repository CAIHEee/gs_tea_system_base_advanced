import os
import sys

from alembic import command
from alembic.config import Config

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)


def get_alembic_config() -> Config:
    return Config(os.path.join(PROJECT_ROOT, "alembic.ini"))


def main() -> None:
    command.upgrade(get_alembic_config(), "head")


if __name__ == "__main__":
    main()
