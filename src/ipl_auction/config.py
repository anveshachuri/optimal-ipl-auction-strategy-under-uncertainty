"""Paths and constants shared by every step."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
CRICSHEET = RAW / "cricsheet"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
REFERENCE = ROOT / "data" / "reference"

AUCTION_PDF = RAW / "auction" / "TATA_IPL_2027_Auction_List_3rd_December.pdf"

# Nothing played on or after this day may influence a 2027 valuation.
AUCTION_DATE = "2026-12-16"
RECENT_MONTHS = 24

COMPETITIONS = {
    "ipl": "Indian Premier League",
    "sma": "Syed Mushtaq Ali Trophy",
    "t20s": "T20 internationals",
    "bbl": "Big Bash League",
    "psl": "Pakistan Super League",
    "cpl": "Caribbean Premier League",
    "sat": "SA20",
    "ilt": "International League T20",
    "mlc": "Major League Cricket",
    "bpl": "Bangladesh Premier League",
    "lpl": "Lanka Premier League",
    "ntb": "T20 Blast",
    "hnd": "The Hundred",
    "ssm": "Super Smash",
}
