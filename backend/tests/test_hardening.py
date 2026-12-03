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
    assert (dist / attack).resolve().is_file()  # the file really exists out there
    assert spa_file(dist, attack) == (dist / "index.html").resolve()


# ------------------------------------------------------------ grounding check
CLAUSE = Segment(
    "C4",
    "Waiting periods",
    3,
    "Specified diseases have a waiting period of 24 months. Pre-existing diseases: 3 years. "
    "A co-payment of 10% applies. Sum insured INR 5,00,000. Cataract is capped at Rs 40,000.",
)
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


# ------------------------------------------------------------ secrets outside development
from app.config import Settings  # noqa: E402
from app.seed import seed_password  # noqa: E402


def _settings(monkeypatch, env, secret):
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("JWT_SECRET", secret)
    return Settings()


@pytest.mark.parametrize("secret", ["change-me-to-a-long-random-string-of-32-plus-chars", "short"])
def test_production_refuses_public_or_short_jwt_secret(monkeypatch, secret):
    with pytest.raises(RuntimeError, match="JWT_SECRET"):
        _settings(monkeypatch, "production", secret).require_secure()


def test_production_accepts_strong_secret_and_dev_accepts_default(monkeypatch):
    _settings(monkeypatch, "production", "k3J9x" * 10).require_secure()
    _settings(monkeypatch, "development", "change-me-to-a-long-random-string-of-32-plus-chars").require_secure()


def test_seed_password_rules(monkeypatch):
    import app.seed as seed

    monkeypatch.delenv("SEED_X", raising=False)
    monkeypatch.setattr(seed, "get_settings", lambda: _settings(monkeypatch, "development", "x" * 40))
    assert seed_password("SEED_X", "Admin@12345") == "Admin@12345"
    monkeypatch.setattr(seed, "get_settings", lambda: _settings(monkeypatch, "production", "x" * 40))
    with pytest.raises(RuntimeError, match="SEED_X"):
        seed_password("SEED_X", "Admin@12345")
    monkeypatch.setenv("SEED_X", "Admin@12345")
    with pytest.raises(RuntimeError):
        seed_password("SEED_X", "Admin@12345")
    monkeypatch.setenv("SEED_X", "a-real-long-password")
    assert seed_password("SEED_X", "Admin@12345") == "a-real-long-password"


# ------------------------------------------------------------ regulatory default
def test_silent_policy_gets_36_month_ped_default():
    from app.services.extract import rule_extract

    out = rule_extract([Segment("C-1", "Sum Insured", 1, "The sum insured is INR 3,00,000.")], "")
    assert out["values"]["ped_wait_months"] == 36 and out["confidence"]["ped_wait_months"] < 0.5


# ------------------------------------------------------------ LLM failures are counted, not hidden
def test_llm_failure_is_recorded(monkeypatch):
    import anthropic

    from app.services import extract as ex
    from app.services import llm_status

    class Boom:
        def __init__(self, *a, **k):
            raise RuntimeError("bad credentials")

    llm_status.reset()
    monkeypatch.setattr(ex.get_settings(), "llm_enabled", "on")
    monkeypatch.setattr(anthropic, "Anthropic", Boom)
    out = ex.extract([CLAUSE], CLAUSE.text)
    assert out["method"] == "rules (LLM failed)"
    s = llm_status.snapshot()["extract"]
    assert s["failed"] == 1 and s["fallback_rate"] == 1.0 and "bad credentials" in s["last_error"]
    llm_status.reset()


# ------------------------------------------------------------ failed-login throttling
from app.services.ratelimit import FailureLimiter  # noqa: E402


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_limiter_blocks_after_max_failures_and_expires():
    clock = FakeClock()
    lim = FailureLimiter(max_failures=3, window_s=60, clock=clock)
    for _ in range(3):
        assert lim.retry_after("1.1.1.1", "a@x") is None
        lim.fail("1.1.1.1", "a@x")
    assert lim.retry_after("1.1.1.1", "a@x") == 60
    assert lim.retry_after("2.2.2.2", "a@x") is None  # another IP is not blocked for this account
    clock.t += 61
    assert lim.retry_after("1.1.1.1", "a@x") is None  # window has passed


def test_limiter_success_clears_account_and_ip_cap_stops_spraying():
    clock = FakeClock()
    lim = FailureLimiter(max_failures=3, window_s=60, ip_factor=2, clock=clock)
    lim.fail("1.1.1.1", "a@x")
    lim.fail("1.1.1.1", "a@x")
    lim.succeed("1.1.1.1", "a@x")
    lim.fail("1.1.1.1", "a@x")
    assert lim.retry_after("1.1.1.1", "a@x") is None  # only 1 failure since the success
    for i in range(3):  # 6 failures in total from this IP
        lim.fail("1.1.1.1", f"user{i}@x")
    assert lim.retry_after("1.1.1.1", "fresh@x") is not None


# ------------------------------------------------------------ migrations
def _migration_cfg(url):
    from alembic.config import Config

    from app.db import BACKEND_DIR

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    cfg.attributes["skip_logging"] = True
    return cfg


def test_migrations_upgrade_downgrade_and_match_models(tmp_path):
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from sqlalchemy import create_engine, inspect

    from app.db import Base

    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    cfg = _migration_cfg(url)
    command.upgrade(cfg, "head")
    eng = create_engine(url)
    with eng.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn, opts={"render_as_batch": True}), Base.metadata)
    assert diff == [], f"models and migrations differ: {diff}"
    command.downgrade(cfg, "base")
    assert set(inspect(eng).get_table_names()) <= {"alembic_version"}
    eng.dispose()


def command_head(cfg) -> str:
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(cfg).get_current_head()


def test_legacy_create_all_database_is_stamped_and_upgraded(tmp_path):
    from alembic import command
    from alembic.migration import MigrationContext
    from sqlalchemy import create_engine, text

    from app.db import BASELINE_REVISION

    url = f"sqlite:///{(tmp_path / 'legacy.db').as_posix()}"
    eng = create_engine(url)
    cfg = _migration_cfg(url)
    # A database as create_all() built it before migrations existed: the baseline
    # tables and no alembic_version table.
    command.upgrade(cfg, BASELINE_REVISION)
    with eng.begin() as conn:
        conn.execute(text("DROP TABLE alembic_version"))
    command.stamp(cfg, BASELINE_REVISION)
    command.upgrade(cfg, "head")
    with eng.connect() as conn:
        assert MigrationContext.configure(conn).get_current_revision() == command_head(cfg)
    eng.dispose()
