import os
import pdfplumber

from extract_route import process_pdf, get_route_letter
from test import process_table_pdf

INPUT_DIR = "Route_PDF"


def detect_table_style(pdf_path: str) -> bool:
    """
    Detect if PDF is table-format (2 directions separated).
    Rule:
      If there are 2+ 'Timings from' headers => table style
    """
    count = 0
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            txt = page.extract_text()
            if not txt:
                continue
            count += txt.lower().count("timings from")
            if count >= 2:
                return True
    return False


def main():
    pdf_files = [
        os.path.join(INPUT_DIR, f)
        for f in os.listdir(INPUT_DIR)
        if f.lower().endswith(".pdf")
    ]

    if not pdf_files:
        print(f"No PDFs found in {INPUT_DIR}")
        return

    for pdf_path in sorted(pdf_files):
        fname = os.path.basename(pdf_path)
        letter = get_route_letter(fname)

        print(f"\n=== Deciding extractor for {fname} (route {letter}) ===")

        if detect_table_style(pdf_path):
            print(" → Detected TABLE format")
            process_table_pdf(pdf_path, letter)
        else:
            print(" → Detected BULLET / LOOP format")
            process_pdf(pdf_path)

    print("\nAll routes processed!")


if __name__ == "__main__":
    main()
