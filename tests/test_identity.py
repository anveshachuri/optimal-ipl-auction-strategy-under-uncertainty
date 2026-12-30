import pandas as pd

from ipl_auction.identity import link, name_score


def test_names_that_match():
    assert name_score("Karun Nair", "KK Nair") == 3
    assert name_score("Balasubramaniam Sachin", "B Sachin") == 3
    assert name_score("Shahrukh Khan", "M Shahrukh Khan") == 5
    assert name_score("M Hemanth Reddy", "M Hemanth Reddy") > name_score("M Hemanth Reddy", "AM Reddy")


def test_names_that_do_not_match():
    assert name_score("Karun Nair", "AS Nair") == 0
    assert name_score("Rohan Rana", "Nitish Rana") == 0


PLAYER = {"list_no": 1, "player": "Rohit Kumar", "country": "India", "state_association": "PCA",
          "ipl_matches": None, "ipl_2026_team": None, "specialism": "BATTER", "age_at_auction": 25.0}


def matches(*people):
    return pd.DataFrame([{"player_id": i, "name": n, "team": t, "competition": "sma",
                          "season": "2026/27", "date": pd.Timestamp("2026-11-20"), "bowl_balls": 0}
                         for i, n, t in people])


def test_name_without_supporting_evidence_is_not_linked():
    out = link(pd.DataFrame([PLAYER]), matches(("x", "Rohit Kumar", "Goa")), {})
    assert out.loc[0, "link"] == "review" and out["player_id"].isna().all()


def test_two_equal_candidates_go_to_review():
    out = link(pd.DataFrame([PLAYER]),
               matches(("x", "Rohit Kumar", "Punjab"), ("y", "Rohit Kumar", "Punjab")), {})
    assert out.loc[0, "link"] == "review"


def test_exact_name_and_state_is_linked():
    out = link(pd.DataFrame([PLAYER]), matches(("x", "Rohit Kumar", "Punjab")), {})
    assert out.loc[0, "player_id"] == "x"
