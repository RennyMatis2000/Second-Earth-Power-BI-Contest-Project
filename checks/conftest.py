import os

import pytest
from recount import starter_dir, starter_present


@pytest.fixture(autouse=True)
def starter_gate(request):
    if request.node.get_closest_marker("starter") is None or starter_present():
        return
    if os.environ.get("CI"):
        pytest.skip(f"CI checkout without the starter CSVs in {starter_dir()}")
    pytest.fail(
        f"The starter CSVs are missing from {starter_dir()}. Unzip the organisers' "
        "earth2_csv.zip there, or point SECOND_EARTH_STARTER_DIR at the folder that holds them."
    )
