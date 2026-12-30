"""Link past squad members to Cricsheet people.

Past squads give better evidence than an auction list: most of these people
played for a known side in a known season. Later matches are used only to work
out who somebody is, never to value them.
"""
import pandas as pd

from .config import INTERIM, PROCESSED, REFERENCE
from .history import TEAMS
from .identity import COUNTRY_SIDES, HOME_LEAGUES, index_words, name_score, same_word, tokens

AUCTION_DAYS = {2025: "2024-11-24", 2026: "2025-12-16"}
SIDE_NAMES = {v: k for k, v in TEAMS.items()}
MIN_SCORE, MIN_MARGIN = 6, 2


def link_people(squads: pd.DataFrame, matches: pd.DataFrame, known: dict, overrides: dict) -> pd.DataFrame:
    ipl = matches[matches["competition"] == "ipl"]
    played = set(zip(ipl["player_id"], ipl["season"], ipl["team"]))
    people = pd.DataFrame({
        "names": matches.groupby("player_id")["name"].agg(lambda s: sorted(set(s))),
        "sides": matches.groupby("player_id")["team"].agg(set),
        "competitions": matches.groupby("player_id")["competition"].agg(set),
    })
    before = {s: ipl[ipl["date"] < d].groupby("player_id").size() for s, d in AUCTION_DAYS.items()}
    index = index_words(people)
    out = []
    for (player, country), rows in squads.groupby(["player", "country"]):
        base = {"player": player, "country": country}
        if player in overrides:
            pid = overrides[player]
            out.append(base | {"player_id": pid, "cricsheet_name": people.at[pid, "names"][-1], "link": "manual"})
            continue
        near = {pid for t in tokens(player) if len(t) > 1
                for word, pids in index.get(t[0].lower(), {}).items() if same_word(word, t) for pid in pids}
        cands = []
        for pid in near:
            p = people.loc[pid]
            ns = max(name_score(player, n) for n in p["names"])
            if not ns:
                continue
            score, why = 0, []
            if any((pid, str(r.season), SIDE_NAMES[r.team]) in played for r in rows.itertuples()):
                score, why = score + 4, why + ["same IPL side and season"]
            if COUNTRY_SIDES.get(country, country) in p["sides"]:
                score, why = score + 3, why + ["country"]
            elif p["competitions"] & HOME_LEAGUES.get(country, set()):
                score, why = score + 2, why + ["home league"]
            elif country == "India" and "sma" in p["competitions"]:
                score, why = score + 1, why + ["plays in India"]
            for r in rows.itertuples():
                if pd.notna(r.ipl_matches_before) and r.ipl_matches_before > 0:
                    gap = abs(before[r.season].get(pid, 0) - r.ipl_matches_before)
                    if gap <= 2:
                        score, why = score + 3, why + ["IPL match count"]
                    elif gap > 5:
                        score, why = score - 4, why + [f"IPL count differs by {gap}"]
                    break
            if known.get((player, country)) == pid:
                score, why = score + 3, why + ["linked in the 2027 list"]
            if score > 0:
                cands.append((ns + score, pid, people.at[pid, "names"][-1], why))
        cands.sort(key=lambda c: (-c[0], c[1]))
        row = base | {"link": "none"}
        if cands:
            top = cands[0]
            margin = top[0] - (cands[1][0] if len(cands) > 1 else 0)
            row |= {"score": top[0], "margin": margin, "evidence": "; ".join(top[3])}
            if top[0] >= MIN_SCORE and margin >= MIN_MARGIN:
                row |= {"player_id": top[1], "cricsheet_name": top[2], "link": "auto"}
            else:
                row |= {"link": "review", "candidates": " | ".join(f"{c[1]} {c[2]} ({c[0]})" for c in cands[:4])}
        out.append(row)
    out = pd.DataFrame(out, columns=["player", "country", "player_id", "cricsheet_name", "link", "score",
                                     "margin", "evidence", "candidates"])
    clash = out["player_id"].notna() & out.duplicated("player_id", keep=False)
    if clash.any():
        raise ValueError(f"one person linked twice: {out.loc[clash, 'player'].tolist()}")
    return out


def unexplained(squads, replaced, links, matches) -> list[tuple]:
    """People who played a season for a side without being in its squad or a replacement."""
    ids = dict(zip(links["player"], links["player_id"]))
    allowed = {(str(r.season), SIDE_NAMES[r.team], ids[r.player]) for r in squads.itertuples()}
    allowed |= {(str(r.season), SIDE_NAMES[r.team], ids.get(r.player_in)) for r in replaced.itertuples()}
    ipl = matches[(matches["competition"] == "ipl") & matches["season"].isin([str(s) for s in AUCTION_DAYS])]
    seen = ipl.drop_duplicates(["season", "team", "player_id"])
    return [(r.season, r.team, r.name_) for r in seen.rename(columns={"name": "name_"}).itertuples()
            if (r.season, r.team, r.player_id) not in allowed]


def with_replacements(squads, replaced, list27) -> pd.DataFrame:
    """Squad rows plus late signings, whose country the source page does not give."""
    country = dict(zip(list27["player"], list27["country"])) | dict(zip(squads["player"], squads["country"]))
    late = pd.DataFrame({"season": replaced["season"], "team": replaced["team"],
                         "player": replaced["player_in"]}).dropna()
    late["country"] = late["player"].map(country).fillna("unknown")
    return pd.concat([squads, late], ignore_index=True)


def main() -> None:
    squads = pd.read_csv(PROCESSED / "past_squads.csv")
    replaced = pd.read_csv(PROCESSED / "past_replacements.csv")
    matches = pd.read_parquet(INTERIM / "player_match.parquet")
    list27 = pd.read_csv(PROCESSED / "player_stats_2027.csv").dropna(subset=["player_id"])
    known = dict(zip(zip(list27["player"], list27["country"]), list27["player_id"]))
    path = REFERENCE / "past_identity_overrides.csv"
    manual = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["player", "player_id"])
    everyone = with_replacements(squads, replaced, list27)
    out = link_people(everyone, matches, known, dict(zip(manual["player"], manual["player_id"])))
    out.to_csv(PROCESSED / "past_identity_links.csv", index=False)
    print(out["link"].value_counts().to_string())
    print("played without being listed:", unexplained(squads, replaced, out, matches) or "nobody")


if __name__ == "__main__":
    main()
