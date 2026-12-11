import argparse
from pathlib import Path

from app import get_public_files, search_archive


def main() -> None:
    parser = argparse.ArgumentParser(description="Search configured public movie and TV catalogs")
    parser.add_argument("title", help="Film or media title")
    parser.add_argument("--output", default="output/results.txt")
    args = parser.parse_args()

    results = search_archive(args.title, rows=30)
    lines = [
        f"# MovieFinder results for: {args.title}",
        "# Catalog pages from all configured sources.",
        "# Direct file URLs are included only when publicly exposed by Internet Archive.",
    ]
    for item in results:
        lines.extend(["", f"## {item['title']} ({item.get('source', 'unknown')})", item["page"]])
        if item.get("source") != "Internet Archive":
            continue
        try:
            for media_file in get_public_files(item["identifier"]):
                lines.append(media_file["url"])
        except Exception as exc:
            lines.append(f"# File metadata unavailable: {type(exc).__name__}")

    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {path} ({len(results)} catalog results)")


if __name__ == "__main__":
    main()
