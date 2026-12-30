import pandas as pd
import pytest

from ipl_auction.config import PROCESSED
from ipl_auction.history import money_lakh, number, parse_retained, person

SQUADS = pd.read_csv(PROCESSED / "past_squads.csv")
TEAMS = pd.read_csv(PROCESSED / "past_team_purses.csv")
TABLE = pd.read_csv(PROCESSED / "past_standings.csv")

RETAINED = """=== Retained players ===
{| class="wikitable"
|+ style="x" | [[Delhi Capitals|<span>Delhi Capitals</span>]]
|-
! scope="col" | No.
! scope="col" | Player
|-
| 1
! scope="row" | {{sortname|Axar|Patel}}
| {{cr|IND}} || {{INRConvert|16.5|c|lk=on}}
|-
| 2
! scope="row" | {{sortname|Tristan|Stubbs}}
| {{cr|SA}} || {{INRConvert|30|l|lk=on}}.
|}
== Auction ==
"""


def test_cells():
    assert person("{{sortname|Arshdeep|Singh|dab=cricketer}} {{dagger}}") == "Arshdeep Singh"
    assert money_lakh("{{INRConvert|13.25|c|lk=on}}") == 1325
    assert money_lakh("{{INRConvert|75|l}}") == 75
    assert number("575*") == 575 and number("{{N/A}}") is None
    with pytest.raises(ValueError):
        number("about 30")


def test_retained_table():
    df = parse_retained(RETAINED, 2025)
    assert df[["team", "player", "country", "price_lakh"]].values.tolist() == [
        ["DC", "Axar Patel", "India", 1650], ["DC", "Tristan Stubbs", "South Africa", 30]]


def test_totals_match_published_figures():
    got = SQUADS.groupby(["season", "how"])["price_lakh"].agg(["size", "sum"])
    assert tuple(got.loc[(2025, "bought")]) == (182, 63915)  # reported as 639.15 crore
    assert got.loc[(2025, "retained"), "size"] == 46
    assert got.loc[(2026, "bought"), "size"] == 77
    assert got.loc[(2026, "retained"), "size"] == 173


def test_no_team_broke_the_rules():
    assert (TEAMS["purse_left_lakh"] >= 0).all()
    assert TEAMS["squad"].between(18, 25).all()
    assert (TEAMS["overseas_retained"] + TEAMS["overseas_bought"] <= 8).all()
    assert not SQUADS.duplicated(["season", "player"]).any()
    assert (SQUADS["price_lakh"] >= SQUADS["base_price_lakh"].fillna(0)).all()


def test_2025_purses_follow_the_fixed_charges():
    """Independent of the published purses: charges were set per retained player."""
    slabs = [1800, 1400, 1100, 1800, 1400]
    for r in TEAMS[TEAMS["season"] == 2025].itertuples():
        charge = max(r.retained_salaries_lakh, sum(slabs[:r.retained_capped]) + 400 * r.retained_uncapped)
        assert r.purse_at_auction_lakh == 12000 - charge, r.team


def test_league_tables():
    for season, points in ((2025, [19, 19, 18, 16, 15, 13, 12, 12, 8, 8]),
                           (2026, [18, 18, 18, 16, 15, 14, 13, 12, 8, 8])):
        t = TABLE[TABLE["season"] == season]
        assert t["points"].tolist() == points and (t["played"] == 14).all()
        assert t.loc[t["champion"], "team"].tolist() == ["RCB"]
