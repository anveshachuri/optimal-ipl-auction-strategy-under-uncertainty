"""Reduce Cricsheet ball-by-ball files to one row per player per match.

Match rows, not career averages, are the base table: any later feature
(recent form, one competition, one phase) is just a different group by.
"""
import json
import zipfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor

import pandas as pd

from .config import COMPETITIONS, CRICSHEET, INTERIM

NOT_BOWLER_WICKETS = {"run out", "retired hurt", "retired out", "retired not out",
                      "obstructing the field", "hit the ball twice", "handled the ball",
                      "timed out"}
NOT_DISMISSALS = {"retired hurt", "retired not out"}
PHASES = ("pp", "mid", "death")
COUNTS = (
    ["bat_runs", "bat_balls", "bat_runs_sq", "bat_dots", "fours", "sixes", "outs",
     "bowl_runs", "bowl_balls", "bowl_deliveries", "bowl_runs_sq", "bowl_dots", "wickets",
     "bowl_boundaries"]
    + [f"bat_{k}_{p}" for p in PHASES for k in ("runs", "balls")]
    + [f"bowl_{k}_{p}" for p in PHASES for k in ("runs", "balls")]
)


def phase(over: int, hundred: bool) -> str:
    """Powerplay, middle or death. Over numbers start at zero."""
    if hundred:  # blocks of five balls; the powerplay is the first 25 balls
        return "pp" if over < 5 else "mid" if over < 15 else "death"
    return "pp" if over < 6 else "mid" if over < 15 else "death"


def summarise_match(match: dict) -> dict[str, dict]:
    """Count batting and bowling events for everyone named in one match."""
    info = match["info"]
    ids = info["registry"]["people"]
    hundred = info.get("balls_per_over", 6) == 5
    rows = {}
    for team, names in info["players"].items():
        for name in names:
            rows[name] = defaultdict(int, player_id=ids.get(name), name=name, team=team)

    for innings in match.get("innings", []):
        if innings.get("super_over"):
            continue
        for over in innings.get("overs", []):
            ph = phase(over["over"], hundred)
            for ball in over["deliveries"]:
                extras = ball.get("extras", {})
                runs = ball["runs"]["batter"]
                boundary = runs in (4, 6) and not ball["runs"].get("non_boundary")
                bat, bowl = rows[ball["batter"]], rows[ball["bowler"]]

                if "wides" not in extras:  # a wide is not a ball faced
                    bat["bat_runs"] += runs
                    bat["bat_balls"] += 1
                    bat["bat_runs_sq"] += runs * runs
                    bat["bat_dots"] += runs == 0
                    bat["fours"] += boundary and runs == 4
                    bat["sixes"] += boundary and runs == 6
                    bat[f"bat_runs_{ph}"] += runs
                    bat[f"bat_balls_{ph}"] += 1

                # Byes, leg byes and penalties are not charged to the bowler.
                conceded = runs + extras.get("wides", 0) + extras.get("noballs", 0)
                legal = "wides" not in extras and "noballs" not in extras
                bowl["bowl_runs"] += conceded
                bowl["bowl_balls"] += legal
                bowl["bowl_deliveries"] += 1
                bowl["bowl_runs_sq"] += conceded * conceded
                bowl["bowl_dots"] += legal and conceded == 0
                bowl["bowl_boundaries"] += boundary
                bowl[f"bowl_runs_{ph}"] += conceded
                bowl[f"bowl_balls_{ph}"] += legal

                for wicket in ball.get("wickets", []):
                    if wicket["kind"] not in NOT_DISMISSALS and wicket["player_out"] in rows:
                        rows[wicket["player_out"]]["outs"] += 1
                    bowl["wickets"] += wicket["kind"] not in NOT_BOWLER_WICKETS
    return rows


def read_competition(comp: str) -> pd.DataFrame:
    out = []
    with zipfile.ZipFile(CRICSHEET / comp / f"{comp}_json.zip") as z:
        for name in z.namelist():
            if not name.endswith(".json"):
                continue
            match = json.loads(z.read(name))
            info = match["info"]
            if info["gender"] != "male":
                continue
            meta = {"match_id": name[:-5], "competition": comp, "season": str(info["season"]),
                    "date": info["dates"][0]}
            for row in summarise_match(match).values():
                if row["player_id"]:
                    out.append(meta | {k: row[k] for k in ("player_id", "name", "team")}
                               | {k: int(row[k]) for k in COUNTS})
    return pd.DataFrame(out)


def build(workers: int = 4) -> pd.DataFrame:
    # Biggest archive first, so one worker is not left finishing it alone.
    comps = sorted(COMPETITIONS, reverse=True,
                   key=lambda c: (CRICSHEET / c / f"{c}_json.zip").stat().st_size)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        df = pd.concat(pool.map(read_competition, comps), ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates(["match_id", "player_id"])
    return df.sort_values(["date", "match_id", "team", "name"], ignore_index=True)


def main() -> None:
    df = build()
    INTERIM.mkdir(parents=True, exist_ok=True)
    df.to_parquet(INTERIM / "player_match.parquet", index=False)
    print(len(df), "player match rows from", df["match_id"].nunique(), "matches")


if __name__ == "__main__":
    main()
