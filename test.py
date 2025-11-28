import os
import re
import csv
import pdfplumber

# ========= CONFIG =========
# Folder that contains ONLY table-format PDFs (Indigo, Red, White, etc.)
INPUT_DIR = "Route_PDF_Table"

OUTPUT_ROUTE_DIR = "Route_CSV"
OUTPUT_TIME_DIR = "Route_Time"

os.makedirs(OUTPUT_ROUTE_DIR, exist_ok=True)
os.makedirs(OUTPUT_TIME_DIR, exist_ok=True)

TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")

UNWANTED_KEYWORDS = [
    "route", "onward", "return", "city", "timings"
]


def get_route_letter(filename: str) -> str:
    """
    Derive a single-letter route code from filename.
    Example: 'Panaji-Smart-City-White-Route-2.pdf' -> 'W'
    Uses the word before 'Route' if possible; otherwise first alpha char.
    """
    base = os.path.splitext(filename)[0]
    tokens = re.split(r"[^A-Za-z]+", base)
    tokens = [t for t in tokens if t]

    for i, tok in enumerate(tokens):
        if tok.lower() == "route" and i > 0:
            return tokens[i - 1][0].upper()

    for ch in base:
        if ch.isalpha():
            return ch.upper()

    return "R"


def normalize_row_text(row_words):
    # row_words: list of dicts with 'text' and 'x0'
    words_sorted = sorted(row_words, key=lambda w: w["x0"])
    raw = "".join(w["text"] for w in words_sorted)
    raw = re.sub(r"\s+", "", raw)  # remove all weird spacing
    # Insert spaces before capital letters that follow lowercase
    spaced = re.sub(r"(?<=[a-z])([A-Z])", r" \1", raw)
    return spaced.strip()


def build_column_rows(page, y_tol=3.0):
    """
    Split words on a page into left/right columns, then cluster into rows.
    Returns: {"left": [row_text,...], "right": [row_text,...]}
    """
    words = page.extract_words(extra_attrs=["x0", "x1", "top"])
    if not words:
        return {"left": [], "right": []}

    mid_x = page.width / 2.0
    rows = {"left": [], "right": []}
    words_sorted = sorted(words, key=lambda w: w["top"])

    for w in words_sorted:
        cx = (w["x0"] + w["x1"]) / 2.0
        side = "left" if cx < mid_x else "right"
        side_rows = rows[side]

        placed = False
        for row in side_rows:
            if abs(w["top"] - row["top"]) <= y_tol:
                row["words"].append(w)
                placed = True
                break

        if not placed:
            side_rows.append({"top": w["top"], "words": [w]})

    # convert rows to text
    for side in ("left", "right"):
        texts = []
        for row in rows[side]:
            txt = normalize_row_text(row["words"])
            if txt:
                texts.append(txt)
        rows[side] = texts

    return rows


def is_stop(line: str) -> bool:
    lw = line.lower()

    # heading like "Panaji Smart C..."
    if lw.startswith("panaji smart"):
        return False

    if any(k in lw for k in UNWANTED_KEYWORDS):
        return False

    return True


def extract_stops_two_columns(pdf):
    """
    Use left column as onward stops, right as return stops.
    Stop when we reach a line that contains 'timings'.

    FIX: if the same row has a stop name + 'Timings from ...',
    we still keep the stop name (e.g. 'Panaji Bus Stand').
    """
    onward = []
    ret = []

    for page in pdf.pages:
        cols = build_column_rows(page)
        left_lines = cols["left"]
        right_lines = cols["right"]

        # LEFT / ONWARD
        for item in left_lines:
            low = item.lower()
            if "timings" in low:
                # try to keep stop name before 'timings'
                idx = low.find("timings")
                stop_part = item[:idx].strip()
                if stop_part and is_stop(stop_part):
                    onward.append(stop_part)
                break
            if is_stop(item):
                onward.append(item)

        # RIGHT / RETURN
        for item in right_lines:
            low = item.lower()
            if "timings" in low:
                idx = low.find("timings")
                stop_part = item[:idx].strip()
                if stop_part and is_stop(stop_part):
                    ret.append(stop_part)
                break
            if is_stop(item):
                ret.append(item)

    # IMPORTANT: do NOT dedupe, so we keep the final stop even if repeated
    return onward, ret


def extract_times_two_columns(pdf):
    """
    For each page, split into left/right columns and
    collect all HH:MM patterns from each side.
    Left -> onward times, right -> return times.
    """
    onward_times = []
    return_times = []

    for page in pdf.pages:
        cols = build_column_rows(page)
        for txt in cols["left"]:
            onward_times.extend(TIME_RE.findall(txt))
        for txt in cols["right"]:
            return_times.extend(TIME_RE.findall(txt))

    return onward_times, return_times


def process_pdf(pdf_path: str):
    filename = os.path.basename(pdf_path)
    letter = get_route_letter(filename)

    print(f"\n=== Extracting 2-column route: {letter} from {pdf_path} ===")

    with pdfplumber.open(pdf_path) as pdf:
        onward_stops, return_stops = extract_stops_two_columns(pdf)
        onward_times, return_times = extract_times_two_columns(pdf)

    if not onward_stops and not return_stops:
        print("WARNING: no stops extracted – check PDF layout.")
        return

    # ----- write stops -----
    onward_stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}1.csv")
    return_stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}2.csv")

    with open(onward_stops_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "stop_name"])
        for i, s in enumerate(onward_stops, 1):
            w.writerow([i, s])

    with open(return_stops_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "stop_name"])
        for i, s in enumerate(return_stops, 1):
            w.writerow([i, s])

    # ----- write times -----
    onward_times_file = os.path.join(OUTPUT_TIME_DIR, f"{letter}1_time.csv")
    return_times_file = os.path.join(OUTPUT_TIME_DIR, f"{letter}2_time.csv")

    with open(onward_times_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "time_hhmm"])
        for i, t in enumerate(onward_times, 1):
            w.writerow([i, t])

    with open(return_times_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "time_hhmm"])
        for i, t in enumerate(return_times, 1):
            w.writerow([i, t])

    print("Done ✔")
    print(f"→ {onward_stops_file} (onward stops)")
    print(f"→ {return_stops_file} (return stops)")
    print(f"→ {onward_times_file} (onward times)")
    print(f"→ {return_times_file} (return times)")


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
        process_pdf(pdf_path)

    print("\nAll table-format routes processed ✔")


if __name__ == "__main__":
    main()
