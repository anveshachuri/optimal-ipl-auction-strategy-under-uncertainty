import pandas as pd
import pytest

from ipl_auction.config import PROCESSED
from ipl_auction.parse_auction import rows_to_frame

ROW = ["8", "2", "AL1", "Ben", "Stokes", "England", "", "04/06/1991", "35", "ALL-ROUNDER", "LHB",
       "RIGHT ARM Fast\nMedium", "122", "114", "43", "45", "", "", "Capped", "200", "Stokes"]


def test_row_is_parsed():
    r = rows_to_frame([ROW]).iloc[0]
    assert (r["player"], r["ipl_matches"], r["reserve_price_lakh"]) == ("Ben Stokes", 45, 200)
    assert r["bowling_style"] == "RIGHT ARM Fast Medium" and r["overseas"]
    assert pd.isna(r["ipl_2026_matches"])


def test_misread_row_is_rejected():
    with pytest.raises(ValueError):
        rows_to_frame([ROW[:-1] + ["Hooda"]])


def test_published_table_is_complete():
    df = pd.read_csv(PROCESSED / "auction_2027_players.csv")
    assert df["list_no"].tolist() == list(range(1, 283))
    assert df["set_no"].nunique() == 39
    assert "dob" not in df
