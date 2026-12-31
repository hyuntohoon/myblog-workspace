#!/usr/bin/env python3
"""Turn a folder of canvas screens (*.dc.html) into HTML files that open in any browser.

Usage: python3 export.py <source folder> <output folder>
"""
import pathlib
import sys


def convert(source: str) -> str:
    title = source.split("<title>")[1].split("</title>")[0]
    helmet = source.split("<helmet>")[1].split("</helmet>")[0].strip()
    body = source.split("</helmet>")[1].split("</x-dc>")[0].strip()
    html = (
        f'<!doctype html>\n<html lang="ko">\n<head>\n<meta charset="utf-8">\n'
        f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{title}</title>\n{helmet}\n</head>\n<body>\n{body}\n</body>\n</html>\n"
    )
    return html.replace(".dc.html", ".html")


def main() -> None:
    src, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    for path in sorted(src.glob("*.dc.html")):
        out = dst / path.name.replace(".dc.html", ".html")
        out.write_text(convert(path.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print(out)


if __name__ == "__main__":
    main()
