"""Regression tests: frontend path traversal (M6) and the extraction grounding check (M2)."""
import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.setdefault("UPLOAD_DIR", f"{_tmp}/up")
os.environ.setdefault("MODEL_DIR", f"{_tmp}/models")

import pytest  # noqa: E402

from app.main import spa_file  # noqa: E402
from app.services.extract import _supported  # noqa: E402
from app.services.ingest import Segment  # noqa: E402


# ------------------------------------------------------------ path traversal
@pytest.fixture()
def dist(tmp_path):
    d = tmp_path / "frontend" / "dist"
    (d / "assets").mkdir(parents=True)
    (d / "index.html").write_text("<html>app</html>")
    (d / "logo.svg").write_text("<svg/>")
    (tmp_path / "secret.env").write_text("JWT_SECRET=leak")
    return d


def test_spa_serves_files_inside_dist(dist):
    assert spa_file(dist, "logo.svg") == (dist / "logo.svg").resolve()


def test_spa_falls_back_to_index(dist):
    index = (dist / "index.html").resolve()
    assert spa_file(dist, "") == index
    assert spa_file(dist, "policies/3") == index


@pytest.mark.parametrize("attack", ["../../secret.env", "../dist/../../secret.env", "assets/../../../secret.env"])
def test_spa_blocks_paths_outside_dist(dist, attack):
    assert (dist / attack).resolve().is_file()          # the file really exists out there
    assert spa_file(dist, attack) == (dist / "index.html").resolve()


# ------------------------------------------------------------ grounding check
CLAUSE = Segment("C4", "Waiting periods", 3,
                 "Specified diseases have a waiting period of 24 months. Pre-existing diseases: 3 years. "
                 "A co-payment of 10% applies. Sum insured INR 5,00,000. Cataract is capped at Rs 40,000.")
SEGS = [CLAUSE]


@pytest.mark.parametrize("value", [24, 36, 0.1, 500000, 40000, {"cataract": 40000}])
def test_grounding_accepts_stated_values(value):
    assert _supported(value, "C4", SEGS)


@pytest.mark.parametrize("value", [99, 0.37, 7777, 2, 4, 50000, {"cataract": 45000}])
def test_grounding_rejects_unstated_values(value):
    assert not _supported(value, "C4", SEGS)


def test_grounding_requires_a_real_clause():
    assert not _supported(24, None, SEGS)
    assert not _supported(24, "C99", SEGS)
