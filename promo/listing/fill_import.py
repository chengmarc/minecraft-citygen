"""Fill in the Store listing in every language at once, for Partner Center's Import listings.

Takes the .csv that Export listing gives, and makes a folder to import: promo/out/store-import/, with the .csv filled in
from localization/ and microsoft.md, and the images from promo/out/store/, which promo/generator/render.py makes. Fields
that microsoft.md leaves empty keep what the export has. Run from the repo root:

    python promo/listing/fill_import.py "<the exported .csv>"
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import sys
from pathlib import Path

LISTING = Path(__file__).resolve().parent
OUT = LISTING.parent / "out"
IMAGES = OUT / "store"
IMPORT = OUT / "store-import"   # Partner Center wants the folder's name in each image's path

FIRST_LANGUAGE = 4   # the columns before it: Field, ID, Type, default

# The .csv's fields, by their heading in the language's page or in microsoft.md.
TEXTS = {
    "Description": "Description",
    "ReleaseNotes": "What's new in this version",
    "ShortDescription": "Short description",
    "MinimumHardwareReq1": "Additional system requirements",
}
SHARED_TEXTS = {
    "CopyrightTrademarkInformation": "Copyright and trademark info",
    "AdditionalLicenseTerms": "Additional license terms",
    "DevStudio": "Developed by",
}
# Lists, one item to a numbered field: the heading, what's between the items, and how many fields there are.
LISTS = {"Feature": ("Product features", "\n", 20), "SearchTerm": ("Keywords", " · ", 7)}
IMAGE_FILES = {
    **{f"DesktopScreenshot{number}": f"screenshot-{number}" for number in range(1, 5)},
    "StoreLogo720x1080": "poster-art-1440x2160",
    "StoreLogo1080x1080": "box-art-2160",
    "StoreLogo300x300": "store-logo-300",
}


def read_page(path: Path) -> dict[str, str]:
    """The text blocks of a page, by the heading right above each."""
    return dict(re.findall(r"^##+ ([^\n]+)\n\n```text\n(.*?)\n```", path.read_text(encoding="utf-8"), re.S | re.M))


def over_limits(page: dict[str, str]) -> list[str]:
    """What in a language's page is over Partner Center's limits."""
    features = page["Product features"].split("\n")
    keywords = page["Keywords"].split(" · ")
    checks = {
        "Description: over 10000 characters": len(page["Description"]) > 10_000,
        "What's new: over 1500 characters": len(page["What's new in this version"]) > 1500,
        "Short description: over 270 characters": len(page["Short description"]) > 270,
        "Product features: over 20": len(features) > 20,
        "Product features: one is over 200 characters": any(len(feature) > 200 for feature in features),
        "Keywords: over 7": len(keywords) > 7,
        "Keywords: one is over 40 characters": any(len(keyword) > 40 for keyword in keywords),
        "Keywords: over 21 words in all": sum(len(keyword.split()) for keyword in keywords) > 21,
        "Additional system requirements: over 200 characters": len(page["Additional system requirements"]) > 200,
    }
    return [problem for problem, found in checks.items() if found]


def listing_fields(code: str) -> dict[str, str]:
    """Every field we fill in, for one language."""
    page = read_page(LISTING / "localization" / f"{code}.md")
    if problems := over_limits(page):
        raise SystemExit(f"{code}.md is over Partner Center's limits: {'; '.join(problems)}")
    shared = read_page(LISTING / "microsoft.md")

    fields = {field: page[heading] for field, heading in TEXTS.items()}
    fields |= {field: shared[heading] for field, heading in SHARED_TEXTS.items()}
    for field, (heading, separator, count) in LISTS.items():
        items = page[heading].split(separator)
        fields |= {f"{field}{number + 1}": items[number] if number < len(items) else "" for number in range(count)}
    fields |= {field: f"{IMPORT.name}/{code}/{file}-{code}.png" for field, file in IMAGE_FILES.items()}
    fields["OverrideLogosForWin10"] = "True"   # show our logos, not the package's
    return fields


def fill(rows: list[list[str]]) -> dict[str, list[str]]:
    """Fill in the export's rows. Returns the text fields that changed, by language."""
    codes = [column.split("-")[0] for column in rows[0][FIRST_LANGUAGE:]]
    ours = sorted(path.stem for path in (LISTING / "localization").glob("*.md"))
    if sorted(codes) != ours:
        raise SystemExit(f"The export's languages are {sorted(codes)}, and localization/ has {ours}")

    by_field = {row[0]: row for row in rows[1:] if row and row[0]}
    changed: dict[str, list[str]] = {}
    for column, code in enumerate(codes, FIRST_LANGUAGE):
        fields = listing_fields(code)
        if missing := fields.keys() - by_field.keys():
            raise SystemExit(f"The export has no field {', '.join(sorted(missing))}: has Partner Center's format changed?")
        changed[code] = [field for field, text in fields.items()
                         if field not in IMAGE_FILES and by_field[field][column] != text]
        for field, text in fields.items():
            by_field[field][column] = text
    return changed


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path, help="the .csv from Export listing")
    export = parser.parse_args().export

    with export.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))
    changed = fill(rows)
    images = [f"{code}/{file}-{code}.png" for code in changed for file in IMAGE_FILES.values()]
    if missing := [image for image in images if not (IMAGES / image).is_file()]:
        raise SystemExit(f"Run promo/generator/render.py store first. Missing: {', '.join(missing)}")

    if IMPORT.exists():
        shutil.rmtree(IMPORT)   # the folder may hold only one .csv
    for image in images:
        (IMPORT / image).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(IMAGES / image, IMPORT / image)
    with (IMPORT / "listing.csv").open("w", encoding="utf-8-sig", newline="") as file:
        csv.writer(file).writerows(rows)

    for code, fields in changed.items():
        print(f"{code}: {len(IMAGE_FILES)} images; texts changed: {', '.join(fields) or 'none'}")
    print(f"\nIn Partner Center, Import listings, choose the folder:\n{IMPORT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
