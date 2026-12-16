"""Run the dbt CLI through Python.

Equivalent to `dbt <args>`. Useful on machines where application control blocks
the .exe launchers in .venv/Scripts. Usage: python scripts/dbt_cli.py build
"""
import sys

from dbt.cli.main import cli

if __name__ == "__main__":
    sys.exit(cli())
