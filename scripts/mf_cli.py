"""Run the MetricFlow CLI (`mf`) through Python.

Equivalent to `mf <args>`. Usage: python scripts/mf_cli.py validate-configs

On Windows, MetricFlow prints emoji status messages; the default console
encoding (cp1252) cannot encode them and the CLI reports a misleading
"Exception found when parsing manifest". Forcing UTF-8 output avoids that.
"""
import sys

for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(encoding="utf-8", errors="replace")

from dbt_metricflow.cli.main import cli  # noqa: E402

if __name__ == "__main__":
    sys.exit(cli())
