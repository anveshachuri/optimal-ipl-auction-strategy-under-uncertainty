"""Download the Cricsheet files the pipeline needs (about 53 MB)."""
from urllib.request import Request, urlopen

from .config import COMPETITIONS, CRICSHEET, RAW

# Fixed page revisions, so a later edit to the page cannot change our data.
WIKI_REVISIONS = {2025: 1389979684, 2026: 1389658431}


def main() -> None:
    files = {f"{c}/{c}_json.zip": f"https://cricsheet.org/downloads/{c}_json.zip" for c in COMPETITIONS}
    files["register/people.csv"] = "https://cricsheet.org/register/people.csv"
    files = {CRICSHEET / name: url for name, url in files.items()}
    for season, revision in WIKI_REVISIONS.items():
        files[RAW / "wikipedia" / f"{season}.wikitext"] = (
            f"https://en.wikipedia.org/w/index.php?oldid={revision}&action=raw")
    for target, url in files.items():
        name = target.relative_to(RAW)
        if target.exists():
            print("have", name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        with urlopen(Request(url, headers={"User-Agent": "ipl-auction-research/0.1"})) as reply:
            partial.write_bytes(reply.read())
        partial.replace(target)
        print("got ", name)


if __name__ == "__main__":
    main()
