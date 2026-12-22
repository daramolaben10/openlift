from pathlib import Path

import pytest
from typer.testing import CliRunner

from openlift.cli.main import app

DATA = str(Path(__file__).resolve().parents[1] / "examples/geo_lift_basic/data.csv")


@pytest.mark.parametrize(
    "args, expected",
    [
        (["match", "--top-k", "3"], "1. "),
        (["power", "--controls", "Leeds,Bristol", "--duration", "14", "--simulations", "3"], "Estimated Power"),
    ],
)
def test_design_commands_run_on_bundled_data(args, expected):
    result = CliRunner().invoke(app, ["design", *args, "--data", DATA, "--target", "Manchester"])
    assert result.exit_code == 0, result.output
    assert expected in result.output
