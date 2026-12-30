"""Download the Cricsheet files the pipeline needs (about 53 MB)."""
from urllib.request import urlretrieve

from .config import COMPETITIONS, CRICSHEET


def main() -> None:
    files = {f"{c}/{c}_json.zip": f"https://cricsheet.org/downloads/{c}_json.zip" for c in COMPETITIONS}
    files["register/people.csv"] = "https://cricsheet.org/register/people.csv"
    for name, url in files.items():
        target = CRICSHEET / name
        if target.exists():
            print("have", name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_suffix(".part")
        urlretrieve(url, partial)
        partial.replace(target)
        print("got ", name)


if __name__ == "__main__":
    main()
