"""Link auction names ("Karun Nair") to Cricsheet names ("KK Nair").

A name alone is weak evidence: India has many players called R Singh. So a name
only makes someone a candidate, and independent facts from the auction list
(state side, country, 2026 IPL side, IPL match count) must back the link up.
Unclear cases are written out for a person to check, never guessed.
"""
import re
import unicodedata
from functools import lru_cache
from difflib import SequenceMatcher

import pandas as pd

from .config import AUCTION_DATE, INTERIM, PROCESSED, REFERENCE

STATE_SIDES = {
    "ACA": {"Andhra"}, "BCA": {"Baroda"}, "BICA": {"Bihar"}, "CAB": {"Bengal"},
    "CAM": {"Mizoram", "Manipur", "Meghalaya"}, "CAP": {"Puducherry"}, "CAU": {"Uttarakhand"},
    "CSCSCA": {"Chhattisgarh"}, "DDCA": {"Delhi"}, "GCA": {"Goa"}, "GUCA": {"Gujarat"},
    "HCA": {"Haryana"}, "HPCA": {"Himachal", "Himachal Pradesh"}, "HYCA": {"Hyderabad (India)"},
    "JKCA": {"Jammu & Kashmir"}, "JSCA": {"Jharkhand"}, "KCA": {"Kerala", "Keralam"},
    "KSCA": {"Karnataka"}, "MACA": {"Maharashtra"}, "MCA": {"Mumbai"}, "MPCA": {"Madhya Pradesh"},
    "OCA": {"Odisha"}, "PCA": {"Punjab"}, "RCA": {"Rajasthan"}, "RSPB": {"Railways"},
    "SCA": {"Saurashtra"}, "TNCA": {"Tamil Nadu"}, "UPCA": {"Uttar Pradesh"},
    "UTCA": {"Chandigarh"}, "VCA": {"Vidarbha"},
}
IPL_SIDES = {
    "CSK": "Chennai Super Kings", "DC": "Delhi Capitals", "GT": "Gujarat Titans",
    "KKR": "Kolkata Knight Riders", "LSG": "Lucknow Super Giants", "MI": "Mumbai Indians",
    "PBKS": "Punjab Kings", "RCB": "Royal Challengers Bengaluru", "RR": "Rajasthan Royals",
    "SRH": "Sunrisers Hyderabad",
}
COUNTRY_SIDES = {"USA": "United States of America"}
# Uncapped overseas players have no T20I side, but they do play their home league.
HOME_LEAGUES = {
    "Australia": {"bbl"}, "England": {"ntb", "hnd"}, "New Zealand": {"ssm"}, "South Africa": {"sat"},
    "Sri Lanka": {"lpl"}, "USA": {"mlc"}, "West Indies": {"cpl"},
}
# Surnames so common that an initial plus a state side proves little.
COMMON = {"singh", "kumar", "sharma", "yadav", "patel", "khan"}
MIN_SCORE, MIN_MARGIN = 4, 2
MIN_DEBUT_AGE = 15


@lru_cache(maxsize=None)
def tokens(name: str) -> tuple[str, ...]:
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return tuple(re.findall(r"[A-Za-z]+", name.replace("'", "")))


def is_initials(token: str) -> bool:
    return token.isupper() and len(token) <= 5


@lru_cache(maxsize=None)
def same_word(a: str, b: str) -> bool:
    a, b = a.lower(), b.lower()
    return a == b or (a[0] == b[0] and min(len(a), len(b)) >= 5 and SequenceMatcher(None, a, b).ratio() >= 0.88)


def name_score(auction: str, cricsheet: str) -> int:
    """0 means the names cannot be the same person; 1 to 5 is increasing support.

    5: every full word matches. 3: the first name matches the first initial.
    2: the first name matches a later initial (common in South Indian names).
    """
    want, have = tokens(auction), tokens(cricsheet)
    words = [t for t in have if not is_initials(t)]
    initials = "".join(t for t in have if is_initials(t))
    full = [w for w in want if not is_initials(w)] or list(want)
    hit = [w for w in full if any(same_word(w, h) for h in words)]
    if not hit or any(not any(same_word(w, h) for w in want) for h in words):
        return 0
    wanted_initials = "".join(w for w in want if is_initials(w))
    if wanted_initials and initials and not set(wanted_initials) & set(initials):
        return 0
    if len(hit) == len(full):
        return 5 if len(want) > 1 else 1
    first = full[0]
    if first in hit:
        return 3
    if first[0].upper() not in initials:
        return 0
    return 3 if initials[0] == first[0].upper() else 2


def profile(matches: pd.DataFrame) -> pd.DataFrame:
    """What Cricsheet knows about each person that the auction list can confirm."""
    g = matches.groupby("player_id")
    out = pd.DataFrame({
        "names": g["name"].agg(lambda s: sorted(set(s))),
        "teams": g["team"].agg(set),
        "matches": g.size(),
        "first_date": g["date"].min(),
        "last_date": g["date"].max(),
        "competitions": g["competition"].agg(set),
        "bowl_balls_per_match": g["bowl_balls"].mean(),
    })
    ipl = matches[matches["competition"] == "ipl"]
    out["ipl"] = ipl.groupby("player_id").size().reindex(out.index, fill_value=0)
    now = ipl[ipl["season"] == "2026"]
    out["ipl_2026_sides"] = now.groupby("player_id")["team"].agg(set).reindex(out.index)
    return out


def evidence(player: pd.Series, cand: pd.Series) -> tuple[int, list[str]]:
    score, why = 0, []
    if player["country"] == "India":
        if cand["teams"] & STATE_SIDES[player["state_association"]]:
            score, why = score + 3, why + ["state side"]
    elif COUNTRY_SIDES.get(player["country"], player["country"]) in cand["teams"]:
        score, why = score + 3, why + ["country"]
    elif cand["competitions"] & HOME_LEAGUES.get(player["country"], set()):
        score, why = score + 2, why + ["home league"]
    listed = 0 if pd.isna(player["ipl_matches"]) else int(player["ipl_matches"])
    gap = abs(listed - cand["ipl"])
    if listed and cand["ipl"] and gap <= 2:
        score, why = score + 3, why + ["IPL match count"]
    elif gap > 5:
        score, why = score - 4, why + [f"IPL count differs by {gap}"]
    side = IPL_SIDES.get(player["ipl_2026_team"])
    if side and isinstance(cand["ipl_2026_sides"], set) and side in cand["ipl_2026_sides"]:
        score, why = score + 2, why + ["2026 IPL side"]
    # A specialist bowler who never bowls is somebody else.
    if player["specialism"] == "BOWLER" and cand["matches"] >= 5 and cand["bowl_balls_per_match"] < 3:
        score, why = score - 4, why + ["does not bowl"]
    if cand["last_date"] < pd.Timestamp(AUCTION_DATE) - pd.DateOffset(years=5):
        score, why = score - 2, why + ["inactive five years"]
    return score, why


def index_words(people: pd.DataFrame) -> dict[str, dict[str, set[str]]]:
    """First letter -> name word -> people carrying it, so we never score everybody."""
    index: dict[str, dict[str, set[str]]] = {}
    for pid, names in people["names"].items():
        for word in {t for n in names for t in tokens(n)}:
            index.setdefault(word[0].lower(), {}).setdefault(word, set()).add(pid)
    return index


def link(players: pd.DataFrame, matches: pd.DataFrame, overrides: dict[int, str]) -> pd.DataFrame:
    people = profile(matches)
    index = index_words(people)
    rows = []
    for _, p in players.iterrows():
        base = {"list_no": p["list_no"], "player": p["player"]}
        if p["list_no"] in overrides:
            pid = overrides[p["list_no"]]
            found = pid in people.index
            rows.append(base | {"player_id": pid if found else None, "link": "manual" if found else "none",
                                "cricsheet_name": people.at[pid, "names"][-1] if found else None})
            continue
        cands = []
        near = set()
        for t in tokens(p["player"]):
            if len(t) > 1:
                for word, pids in index.get(t[0].lower(), {}).items():
                    if same_word(word, t):
                        near |= pids
        for pid in sorted(near):
            names = people.at[pid, "names"]
            # Overseas names always carry the surname; Indian ones may not ("B Sachin").
            if p["country"] != "India":
                last = tokens(p["player"])[-1]
                names = [n for n in names if any(same_word(last, t) for t in tokens(n))] or [""]
            ns = max(name_score(p["player"], n) for n in names)
            if ns:
                cand = people.loc[pid]
                born = pd.Timestamp(AUCTION_DATE) - pd.Timedelta(days=365.25 * p["age_at_auction"])
                if (cand["first_date"] - born).days < 365.25 * MIN_DEBUT_AGE:
                    continue
                extra, why = evidence(p, cand)
                # A name plus nothing else is never enough.
                cands.append((ns + extra, extra, pid, people.at[pid, "names"][-1], why, ns))
        cands.sort(key=lambda c: (-c[0], c[2]))
        row = base | {"link": "none"}
        good = [c for c in cands if c[1] > 0]
        if good:
            top = good[0]
            margin = top[0] - (good[1][0] if len(good) > 1 else 0)
            row |= {"score": top[0], "margin": margin, "evidence": "; ".join(top[4])}
            bowls = (p["specialism"] in ("BOWLER", "ALL-ROUNDER")
                     and people.at[top[2], "bowl_balls_per_match"] >= 10)
            weak = (top[5] < 5 and not bowls and tokens(p["player"])[-1].lower() in COMMON
                    and top[4] in (["state side"], ["home league"]))
            if top[0] >= MIN_SCORE and margin >= MIN_MARGIN and not weak:
                row |= {"player_id": top[2], "cricsheet_name": top[3], "link": "auto"}
            else:
                row["link"] = "review"
        elif cands:
            row["link"] = "review"
        if row["link"] == "review":
            row["candidates"] = " | ".join(f"{c[2]} {c[3]} ({c[0]})" for c in cands[:4])
        rows.append(row)
    out = pd.DataFrame(rows, columns=["list_no", "player", "player_id", "cricsheet_name", "link",
                                      "score", "margin", "evidence", "candidates"])
    text = ["player_id", "cricsheet_name", "evidence", "candidates"]
    out[text] = out[text].astype(object)
    # One Cricsheet person cannot be two auction players.
    clash = out["player_id"].notna() & out.duplicated("player_id", keep=False)
    out.loc[clash, "candidates"] = out.loc[clash, "player_id"] + " also linked to another player"
    out.loc[clash, "link"] = "review"
    out.loc[clash, ["player_id", "cricsheet_name"]] = None
    return out


def main() -> None:
    players = pd.read_csv(PROCESSED / "auction_2027_players.csv")
    matches = pd.read_parquet(INTERIM / "player_match.parquet")
    path = REFERENCE / "identity_overrides.csv"
    manual = pd.read_csv(path) if path.exists() else pd.DataFrame(columns=["list_no", "player_id"])
    out = link(players, matches, dict(zip(manual["list_no"], manual["player_id"])))
    out.to_csv(PROCESSED / "identity_links.csv", index=False)
    print(out["link"].value_counts().to_string())


if __name__ == "__main__":
    main()
