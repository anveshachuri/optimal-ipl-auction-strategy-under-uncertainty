"""Player statistics as they stood on auction day, plus how much evidence backs them."""
import pandas as pd

from .config import AUCTION_DATE, INTERIM, PROCESSED, RECENT_MONTHS
from .matches import COUNTS, PHASES


def rate(top: pd.Series, bottom: pd.Series, scale: float = 1.0) -> pd.Series:
    """A rate with no balls behind it is unknown, not zero."""
    return (scale * top / bottom.where(bottom > 0)).astype(float).round(3)


def summarise(matches: pd.DataFrame) -> pd.DataFrame:
    g = matches.groupby("player_id")
    t = g[COUNTS].sum()
    out = pd.DataFrame({"matches": g.size(), "bat_runs": t["bat_runs"], "bat_balls": t["bat_balls"]})
    out["strike_rate"] = rate(t["bat_runs"], t["bat_balls"], 100)
    out["bat_average"] = rate(t["bat_runs"], t["outs"])
    out["boundary_pct"] = rate(t["fours"] + t["sixes"], t["bat_balls"], 100)
    out["bat_dot_pct"] = rate(t["bat_dots"], t["bat_balls"], 100)
    for p in PHASES:
        out[f"strike_rate_{p}"] = rate(t[f"bat_runs_{p}"], t[f"bat_balls_{p}"], 100)
    out["bowl_balls"], out["wickets"] = t["bowl_balls"], t["wickets"]
    out["economy"] = rate(t["bowl_runs"], t["bowl_balls"], 6)
    out["balls_per_wicket"] = rate(t["bowl_balls"], t["wickets"])
    out["bowl_dot_pct"] = rate(t["bowl_dots"], t["bowl_balls"], 100)
    for p in PHASES:
        out[f"economy_{p}"] = rate(t[f"bowl_runs_{p}"], t[f"bowl_balls_{p}"], 6)
    return out


def evidence_level(row: pd.Series) -> str:
    """Balls in the player's main skill: about 5 innings is thin, about 25 is good."""
    bat, bowl = row["career_bat_balls"], row["career_bowl_balls"]
    balls = {"BOWLER": bowl, "ALL-ROUNDER": max(bat, bowl)}.get(row["specialism"], bat)
    return "none" if balls == 0 else "thin" if balls < 120 else "fair" if balls < 500 else "good"


def known_gap(row: pd.Series) -> str | None:
    if row["country"] == "Afghanistan":
        return "Afghanistan matches withheld by Cricsheet"
    if row["country"] == "India":
        return "SMAT 2024/25 mostly missing, 2025/26 absent"
    return None


def build(players, links, matches, as_of=AUCTION_DATE) -> pd.DataFrame:
    as_of = pd.Timestamp(as_of)
    past = matches[matches["date"] < as_of]  # no peeking past the auction
    recent = past[past["date"] >= as_of - pd.DateOffset(months=RECENT_MONTHS)]
    df = players.merge(links[["list_no", "player_id", "cricsheet_name", "link"]], on="list_no")
    for prefix, part in (("career", past), ("recent", recent)):
        stats = summarise(part).add_prefix(f"{prefix}_")
        df = df.merge(stats, left_on="player_id", right_index=True, how="left")
        counts = [f"{prefix}_{c}" for c in ("matches", "bat_balls", "bowl_balls")]
        df[counts] = df[counts].fillna(0).astype(int)
    df["evidence"] = df.apply(evidence_level, axis=1)
    df["known_gap"] = df.apply(known_gap, axis=1)
    return df


def main() -> None:
    df = build(pd.read_csv(PROCESSED / "auction_2027_players.csv"),
               pd.read_csv(PROCESSED / "identity_links.csv"),
               pd.read_parquet(INTERIM / "player_match.parquet"))
    df.to_csv(PROCESSED / "player_stats_2027.csv", index=False)
    print(df["evidence"].value_counts().to_string())


if __name__ == "__main__":
    main()
