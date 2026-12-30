"""Turn the auction list PDF into one tidy row per player."""
import pandas as pd
import pdfplumber

from .config import AUCTION_DATE, AUCTION_PDF, PROCESSED

COLUMNS = [
    "list_no", "set_no", "set_code", "first_name", "surname", "country", "state_association",
    "dob", "age_on_list", "specialism", "batting_hand", "bowling_style", "test_caps", "odi_caps",
    "t20i_caps", "ipl_matches", "ipl_2026_team", "ipl_2026_matches", "status",
    "reserve_price_lakh", "surname_repeat",
]
INTEGERS = ["list_no", "set_no", "age_on_list", "test_caps", "odi_caps", "t20i_caps",
            "ipl_matches", "ipl_2026_matches", "reserve_price_lakh"]


def rows_to_frame(rows: list[list[str]]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=COLUMNS)
    df = df.apply(lambda s: s.fillna("").str.replace(r"\s+", " ", regex=True).str.strip())
    df = df.replace("", pd.NA)
    for col in INTEGERS:
        df[col] = pd.to_numeric(df[col]).astype("Int64")
    # The PDF prints the surname twice. If the two differ, a row was misread.
    bad = df[df["surname"] != df["surname_repeat"]]
    if len(bad):
        raise ValueError(f"surname columns disagree on rows {bad['list_no'].tolist()}")
    dob = pd.to_datetime(df["dob"], format="%d/%m/%Y")
    df["age_at_auction"] = ((pd.Timestamp(AUCTION_DATE) - dob).dt.days / 365.25).round(1)
    df["overseas"] = df["country"] != "India"
    df.insert(1, "player", df["first_name"].fillna("") + " " + df["surname"])
    df["player"] = df["player"].str.strip()
    # A blank cap count stays blank: the list does not say zero, so neither do we.
    return df.drop(columns=["surname_repeat", "dob"])


def parse(path=AUCTION_PDF) -> pd.DataFrame:
    rows = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            rows += [r for r in page.extract_table() if r[0] and r[0].strip().isdigit()]
    df = rows_to_frame(rows)
    if df["list_no"].tolist() != list(range(1, len(df) + 1)):
        raise ValueError("serial numbers are not consecutive, some rows were lost")
    return df


def main() -> None:
    df = parse()
    PROCESSED.mkdir(parents=True, exist_ok=True)
    df.to_csv(PROCESSED / "auction_2027_players.csv", index=False)
    print(len(df), "players in", df["set_no"].nunique(), "sets")


if __name__ == "__main__":
    main()
