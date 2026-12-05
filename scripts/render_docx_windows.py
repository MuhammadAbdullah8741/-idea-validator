from __future__ import annotations

import argparse
from pathlib import Path

import fitz
import win32com.client


def main() -> None:
    parser = argparse.ArgumentParser(description="Render DOCX pages through installed Word on Windows.")
    parser.add_argument("input", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    source = args.input.resolve()
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    pdf = output / f"{source.stem}.pdf"

    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        document = word.Documents.Open(str(source), ReadOnly=True)
        try:
            document.ExportAsFixedFormat(str(pdf), 17)
        finally:
            document.Close(False)
    finally:
        word.Quit()

    rendered = fitz.open(pdf)
    try:
        for index, page in enumerate(rendered, 1):
            pixmap = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
            pixmap.save(output / f"page-{index}.png")
        print(f"rendered_pages={len(rendered)} pdf={pdf}")
    finally:
        rendered.close()


if __name__ == "__main__":
    main()
