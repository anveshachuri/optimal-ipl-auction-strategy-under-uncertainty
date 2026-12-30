import numpy as np
import pandas as pd
import pytest

from ipl_auction.features import build
from ipl_auction.matches import COUNTS
from ipl_auction.shrinkage import estimate, fit_prior


def test_prior_recovers_known_spread():
    rng = np.random.default_rng(0)
    balls = rng.integers(50, 2000, 1500)
    skill = rng.normal(1.3, 0.15, 1500)
    s = 1.6
    runs = rng.normal(skill * balls, s * np.sqrt(balls))
    squares = (balls - 1) * s**2 + runs**2 / balls
    mu, tau2, s2 = fit_prior(runs, balls, squares)
    assert mu == pytest.approx(1.3, abs=0.02)
    assert tau2**0.5 == pytest.approx(0.15, abs=0.02)
    assert s2**0.5 == pytest.approx(s, abs=0.02)


def rows(pid, balls, runs, date="2026-01-01"):
    return {"player_id": pid, "date": pd.Timestamp(date), "match_id": pid + date,
            **{c: 0 for c in COUNTS}, "bat_balls": balls, "bat_runs": runs,
            "bat_runs_sq": 4 * runs}


def test_little_evidence_is_pulled_harder_and_no_evidence_is_not_zero():
    m = pd.DataFrame([rows("a", 2000, 2400), rows("b", 2000, 3200), rows("c", 10, 25)])
    roles = pd.DataFrame({"player_id": ["a", "b", "c", None], "specialism": "BATTER"})
    e = estimate(roles, m)
    w = e["strike_rate_own_weight"]
    assert w[0] > w[2] > w[3] == 0
    assert e["strike_rate_est"][2] < 250
    assert e["strike_rate_est"][3] == pytest.approx(e["strike_rate_role_mean"][3])
    assert e["strike_rate_sd"][3] == e["strike_rate_sd"].max()


def test_matches_on_or_after_auction_day_are_ignored():
    m = pd.DataFrame([rows("a", 10, 10, "2026-12-15"), rows("a", 10, 60, "2026-12-16")])
    players = pd.DataFrame({"list_no": [1], "country": ["India"], "specialism": ["BATTER"]})
    links = pd.DataFrame({"list_no": [1], "player_id": ["a"], "cricsheet_name": ["A"], "link": ["auto"]})
    out = build(players, links, m)
    assert out.loc[0, "career_strike_rate"] == 100
