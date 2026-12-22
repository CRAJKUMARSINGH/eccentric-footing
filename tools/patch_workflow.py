"""Patch Jinalaya/ paths in the GitHub Actions workflow to their new location."""
from pathlib import Path

WF = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "jinalaya-review.yml"

REPLACEMENTS = [
    ("'Jinalaya/review_runner.py'",
     "'design-projects/rajat-villa/jinalaya/review_runner.py'"),
    ("'Jinalaya/review_design.py'",
     "'design-projects/rajat-villa/jinalaya/review_design.py'"),
    ("base = Path('Jinalaya')",
     "base = Path('design-projects/rajat-villa/jinalaya')"),
    ("Jinalaya/agents/board.md",
     "design-projects/rajat-villa/jinalaya/agents/board.md"),
    # source_url link in issue body
    ("source_url}Jinalaya/agents/board.md",
     "source_url}design-projects/rajat-villa/jinalaya/agents/board.md"),
]


def main():
    text = WF.read_text(encoding="utf-8")
    for old, new in REPLACEMENTS:
        if old in text:
            text = text.replace(old, new)
            print(f"  replaced: {old!r}")
        else:
            print(f"  NOT FOUND: {old!r}")

    WF.write_text(text, encoding="utf-8")

    # Verify no Jinalaya/ remains
    remaining = [line for line in text.splitlines() if "Jinalaya/" in line]
    if remaining:
        print(f"\nWARNING: {len(remaining)} lines still contain 'Jinalaya/':")
        for ln in remaining:
            print(f"  {ln.strip()}")
    else:
        print("\nClean: no 'Jinalaya/' references remain in workflow.")


if __name__ == "__main__":
    main()
