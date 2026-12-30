"""Past auctions: retained squads with salaries, and sold players with prices.

Source: the two Wikipedia lists of personnel changes, read as wikitext so that
every number is parsed, never retyped.
"""
import re

import pandas as pd

from .config import PROCESSED, RAW, REFERENCE

WIKI = RAW / "wikipedia"
SEASONS = (2025, 2026)
TEAMS = {
    "Chennai Super Kings": "CSK", "Delhi Capitals": "DC", "Gujarat Titans": "GT",
    "Kolkata Knight Riders": "KKR", "Lucknow Super Giants": "LSG", "Mumbai Indians": "MI",
    "Punjab Kings": "PBKS", "Rajasthan Royals": "RR", "Royal Challengers Bengaluru": "RCB",
    "Sunrisers Hyderabad": "SRH",
}
COUNTRIES = {
    "IND": "India", "AUS": "Australia", "ENG": "England", "SA": "South Africa", "RSA": "South Africa",
    "NZ": "New Zealand", "NZL": "New Zealand", "SL": "Sri Lanka", "SRI": "Sri Lanka",
    "WI": "West Indies", "WIN": "West Indies", "WIN2": "West Indies", "AFG": "Afghanistan",
    "BAN": "Bangladesh", "ZIM": "Zimbabwe", "USA": "USA", "IRE": "Ireland", "IRL": "Ireland",
}
TOTAL_PURSE_LAKH = {2025: 12000, 2026: 12500}
# Same person, written differently between tables or on the 2027 list.
ALIASES = {
    "Rasikh Salam Dar": "Rasikh Salam", "Digvesh Singh": "Digvesh Rathi",
    "Harnoor Pannu": "Harnoor Singh", "Allah Ghazanfar": "Allah Mohammad Ghazanfar",
    "Tejasvi Singh": "Tejasvi Dahiya", "Sahil Parekh": "Sahil Parakh",
    "Prithvi Raj Yarra": "Prithvi Raj",
}


def clean(text: str) -> str:
    text = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", text, flags=re.S)
    return re.sub(r"(?<!\n)\n(?=\|\|)", "", text)


def section(text: str, title: str) -> str:
    """The body under a heading, up to the next heading of any level."""
    m = re.search(rf"^=+ *{re.escape(title)} *=+ *$(.*?)(?=^=+[^=\n]+=+ *$|\Z)", text, re.S | re.M)
    if not m:
        raise ValueError(f"no section called {title}")
    return m.group(1)


def tables(text: str) -> list[str]:
    return re.findall(r"^\{\|.*?^\|\}", text, re.S | re.M)


def person(cell: str) -> str:
    m = re.search(r"\{\{sortname\|([^|}]*)\|([^|}]*)", cell, re.I)
    if m:
        return f"{m.group(1).strip()} {m.group(2).strip()}".strip()
    m = re.search(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", cell)
    if m:
        return m.group(1).strip()
    raise ValueError(f"no player name in {cell!r}")


def country(cell: str) -> str:
    return COUNTRIES[re.search(r"\{\{cr\w*\|([A-Za-z0-9]+)", cell).group(1).upper()]


def team(cell: str) -> str | None:
    m = re.search(r"\[\[([^|\]]+)", cell)
    return TEAMS.get(m.group(1).strip()) if m else None


def money_lakh(cell: str) -> int:
    m = re.search(r"\{\{INR ?Convert\|([\d.,]+)\|([cl])", cell, re.I)
    return round(float(m.group(1).replace(",", "")) * (100 if m.group(2).lower() == "c" else 1))


def number(cell: str) -> int | None:
    """An integer, or None where the page says not available. Footnote stars are dropped."""
    digits = cell.replace(",", "").rstrip("*").strip()
    if digits.isdigit():
        return int(digits)
    if "N/A" in cell.upper():
        return None
    raise ValueError(f"expected a number, got {cell!r}")


def rows(table: str) -> list[list[str]]:
    """Cells of each data row, with templates and links kept whole."""
    out = []
    for block in re.split(r"^\|- *.*$", table, flags=re.M)[1:]:
        if 'scope="row"' not in block:
            continue
        cells = []
        for line in block.strip().splitlines():
            line = line.strip()
            if line.startswith("|}") or not line:
                continue
            line = re.sub(r'^! *scope="row"[^|]*\|', "", line)
            cells += [c.strip() for c in line.lstrip("|").split("||")]
        out.append(cells)
    return out


def headers(table: str) -> list[str]:
    head = []
    for line in re.findall(r'^! *scope="col"[^|]*\|(.*)$', table, re.M):
        head.append(re.sub(r"<.*|\(.*|\{\{.*", "", line).strip())
    return head


def parse_retained(text: str, season: int) -> pd.DataFrame:
    out = []
    for table in tables(section(text, "Retained players")):
        side = team(re.search(r"^\|\+.*$", table, re.M).group(0))
        for no, name, nation, pay in (r[:4] for r in rows(table)):
            out.append({"season": season, "team": side, "player": person(name), "country": country(nation),
                        "how": "retained", "price_lakh": money_lakh(pay)})
    return pd.DataFrame(out)


def parse_sold(text: str, season: int) -> pd.DataFrame:
    out = []
    for table in tables(section(text, "Sold players")):
        caption = re.sub(r"<.*", "", re.search(r"^\|\+(.*)$", table, re.M).group(1))
        head = headers(table)
        for cells in rows(table):
            if len(cells) != len(head):
                raise ValueError(f"{len(cells)} cells for {len(head)} headers: {cells}")
            r = dict(zip(head, cells))
            matches = r["No. of IPL matches"]
            out.append({
                "season": season, "team": team(r[f"{season} IPL team"]), "player": person(r["Name"]),
                "country": country(r["Country"]), "how": "bought",
                "price_lakh": number(r["Auctioned price"]),
                "base_price_lakh": number(r["Base price"]), "list_no": number(r["No."]),
                "auction_set": caption.split("|")[-1].strip(), "previous_team": team(r[f"{season - 1} IPL team"]),
                "role": r.get("Role"), "category": r.get("Category"),
                "ipl_matches_before": number(matches),
                "right_to_match": "{{dagger}}" in r["Name"],
            })
    return pd.DataFrame(out)


def parse_replacements(text: str, season: int) -> pd.DataFrame:
    """Players lost after the auction and who was signed in their place, if anyone."""
    out = []
    for r in rows(tables(section(text, "Withdrawn players"))[0]):
        signed = "sortname" in r[5]
        out.append({"season": season, "team": team(r[1]), "player_out": person(r[0]),
                    "price_out_lakh": money_lakh(r[2]), "reason": r[3], "date_out": r[4],
                    "player_in": person(r[5]) if signed else None,
                    "price_in_lakh": money_lakh(r[6]) if signed else None,
                    "temporary": "{{double dagger}}" in r[5]})
    df = pd.DataFrame(out).replace({"player_out": ALIASES, "player_in": ALIASES})
    df["price_in_lakh"] = df["price_in_lakh"].astype("Int64")
    df["date_out"] = pd.to_datetime(df["date_out"], format="%d %B %Y").dt.date
    return df


def parse_summary(text: str, season: int) -> pd.DataFrame:
    """The page's own head count per team, used only to check the parse."""
    out = []
    for cells in rows(tables(section(text, "Summary"))[0]):
        if team(cells[0]):
            n = [int(c) for c in cells[1:10]]
            out.append({"season": season, "team": team(cells[0]), "retained_capped": n[0],
                        "retained_uncapped": n[1], "retained": n[2], "bought": n[5], "squad": n[8]})
    return pd.DataFrame(out)


def team_table(squads: pd.DataFrame, summary: pd.DataFrame, published: pd.DataFrame) -> pd.DataFrame:
    """Money and slots per team.

    The published purse is used as is. It can be lower than total purse minus
    salaries, because the league charged fixed sums for some retained players
    even when the team paid them less. That gap is retention_surcharge_lakh.
    """
    keys = ["season", "team"]
    out = summary.copy()
    for how, col in (("retained", "retained_salaries_lakh"), ("bought", "auction_spend_lakh")):
        spent = squads[squads["how"] == how].groupby(keys)["price_lakh"].sum().rename(col)
        out = out.merge(spent, on=keys)
    overseas = squads[squads["country"] != "India"].groupby([*keys, "how"]).size().unstack(fill_value=0)
    out = out.merge(overseas.add_prefix("overseas_"), on=keys)
    out = out.merge(published[[*keys, "purse_crore"]], on=keys)
    out["purse_at_auction_lakh"] = (out.pop("purse_crore") * 100).round().astype(int)
    out["retention_surcharge_lakh"] = (out["season"].map(TOTAL_PURSE_LAKH) - out["retained_salaries_lakh"]
                                       - out["purse_at_auction_lakh"])
    out["purse_left_lakh"] = out["purse_at_auction_lakh"] - out["auction_spend_lakh"]
    return out


def apply_fixes(squads: pd.DataFrame, fixes: pd.DataFrame) -> pd.DataFrame:
    """Fill holes in the source from data/reference, where each fix names its own source."""
    squads = squads.copy()
    for f in fixes.itertuples():
        here = (squads["season"] == f.season) & (squads["player"] == f.player)
        if here.any():
            squads.loc[here, ["price_lakh", "base_price_lakh"]] = [f.price_lakh, f.base_price_lakh]
        else:
            new = {c: getattr(f, c) for c in ("season", "team", "player", "country", "how",
                                              "price_lakh", "base_price_lakh", "role")}
            squads = pd.concat([squads, pd.DataFrame([new])], ignore_index=True)
    return squads


def build() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    squads, summary, replaced = [], [], []
    for season in SEASONS:
        text = clean((WIKI / f"{season}.wikitext").read_text(encoding="utf-8"))
        squads += [parse_retained(text, season), parse_sold(text, season)]
        summary.append(parse_summary(text, season))
        replaced.append(parse_replacements(text, season))
    squads, summary = pd.concat(squads, ignore_index=True), pd.concat(summary, ignore_index=True)
    squads = apply_fixes(squads, pd.read_csv(REFERENCE / "past_auction_fixes.csv"))
    squads["player"] = squads["player"].replace(ALIASES)
    squads["right_to_match"] = squads["right_to_match"].eq(True)
    counts = squads.groupby(["season", "team", "how"]).size().unstack()
    want = summary.set_index(["season", "team"])
    if not (counts["retained"].eq(want["retained"]).all() and counts["bought"].eq(want["bought"]).all()):
        raise ValueError("player rows do not add up to the page's own summary table")
    for col in ("price_lakh", "base_price_lakh", "list_no", "ipl_matches_before"):
        squads[col] = squads[col].astype("Int64")
    squads = squads.sort_values(["season", "team", "how", "price_lakh"],
                                ascending=[True, True, False, False], kind="stable", ignore_index=True)
    return squads, team_table(squads, summary, pd.read_csv(REFERENCE / "published_purses.csv")), \
        pd.concat(replaced, ignore_index=True)


def main() -> None:
    squads, teams, replaced = build()
    replaced.to_csv(PROCESSED / "past_replacements.csv", index=False)
    squads.to_csv(PROCESSED / "past_squads.csv", index=False)
    teams.to_csv(PROCESSED / "past_team_purses.csv", index=False)
    print(squads.groupby(["season", "how"])["price_lakh"].agg(["size", "sum"]).to_string())


if __name__ == "__main__":
    main()
