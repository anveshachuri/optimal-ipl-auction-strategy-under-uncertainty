"""League tables worked out from the matches themselves."""
import json
import zipfile
from collections import defaultdict

import pandas as pd

from .config import CRICSHEET, PROCESSED
from .history import SEASONS, TEAMS

# 8 May 2025, Punjab v Delhi: stopped by floodlight failure and played again on
# 24 May. Only the second match counts in the official table.
REPLAYED = {"1473495.json"}
# 17 May 2025: washed out before the toss, so Cricsheet has no file for it.
# https://www.onmanorama.com/sports/cricket/2025/05/17/ipl-2025-rcb-vs-kkr-rain-abandoned-india-pakistan-tensions.html
WASHED_OUT = {2025: [("Royal Challengers Bengaluru", "Kolkata Knight Riders")]}


def innings_totals(innings: dict, quota: int) -> tuple[int, int]:
    """Runs and balls for net run rate. A side bowled out is charged its full overs."""
    runs = balls = outs = 0
    for over in innings["overs"]:
        for d in over["deliveries"]:
            runs += d["runs"]["total"]
            balls += not ({"wides", "noballs"} & set(d.get("extras", {})))
            outs += sum(w["kind"] not in ("retired hurt", "retired not out") for w in d.get("wickets", []))
    return runs, quota if outs >= 10 else balls


def table(matches: list[dict]) -> pd.DataFrame:
    t = defaultdict(lambda: defaultdict(float))
    for m in matches:
        info = m["info"]
        winner = info["outcome"].get("winner") or info["outcome"].get("eliminator")
        for side in info["teams"]:
            row = t[TEAMS[side]]
            row["played"] += 1
            row["won"] += winner == side
            row["lost"] += winner is not None and winner != side
            row["no_result"] += winner is None
        if winner is None:
            continue
        inns = [i for i in m["innings"] if not i.get("super_over")]
        target = inns[1].get("target", {})
        quota = round(float(target.get("overs", 20)) * 6) if float(target.get("overs", 20)).is_integer() else 120
        first, second = innings_totals(inns[0], quota), innings_totals(inns[1], quota)
        if info["outcome"].get("method") == "D/L":  # first side is credited with the revised target
            first = (target["runs"] - 1, quota)
        a, b = TEAMS[inns[0]["team"]], TEAMS[inns[1]["team"]]
        for side, made, given in ((a, first, second), (b, second, first)):
            for key, value in zip(("rf", "bf", "ra", "ba"), (*made, *given)):
                t[side][key] += value
    df = pd.DataFrame(t).T.fillna(0)
    df["points"] = 2 * df["won"] + df["no_result"]
    df["net_run_rate"] = (6 * df["rf"] / df["bf"] - 6 * df["ra"] / df["ba"]).round(3)
    df = df.sort_values(["points", "won", "net_run_rate"], ascending=False)
    cols = ["played", "won", "lost", "no_result", "points"]
    df[cols] = df[cols].astype(int)
    df.insert(0, "position", range(1, len(df) + 1))
    return df[["position", *cols, "net_run_rate"]].rename_axis("team").reset_index()


def build() -> pd.DataFrame:
    league, champion = defaultdict(list), {}
    with zipfile.ZipFile(CRICSHEET / "ipl" / "ipl_json.zip") as z:
        for name in z.namelist():
            if not name.endswith(".json") or name in REPLAYED:
                continue
            m = json.loads(z.read(name))
            season, stage = str(m["info"]["season"]), m["info"].get("event", {}).get("stage")
            if season not in map(str, SEASONS):
                continue
            if stage is None:
                league[int(season)].append(m)
            elif stage == "Final":
                champion[int(season)] = TEAMS[m["info"]["outcome"]["winner"]]
    out = []
    for season in SEASONS:
        washed = [{"info": {"outcome": {}, "teams": pair}} for pair in WASHED_OUT.get(season, [])]
        t = table(league[season] + washed)
        t.insert(0, "season", season)
        t["champion"] = t["team"] == champion[season]
        out.append(t)
    return pd.concat(out, ignore_index=True)


def main() -> None:
    df = build()
    df.to_csv(PROCESSED / "past_standings.csv", index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
