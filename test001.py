import os
import re
import csv
import pdfplumber

# ========= CONFIG =========
INPUT_DIR = "Route_PDF"
OUTPUT_ROUTE_DIR = "Route_CSV"
OUTPUT_TIME_DIR = "Route_Time"

os.makedirs(OUTPUT_ROUTE_DIR, exist_ok=True)
os.makedirs(OUTPUT_TIME_DIR, exist_ok=True)

TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")

COLOR_LETTER_MAP = {
    "blue": "B",
    "green": "G",
    "indigo": "I",
    "orange": "O",
    "red": "R",
    "violet": "V",
    "yellow": "Y",
}

UNWANTED_KEYWORDS = [
    "route", "onward", "return", "city", "timings"
]


# ========= COMMON HELPERS =========

def get_route_letter(filename: str) -> str:
    lower = filename.lower()
    for color, letter in COLOR_LETTER_MAP.items():
        if color in lower:
            return letter
    for ch in filename:
        if ch.isalpha():
            return ch.upper()
    return "R"


def normalize_row_text(row_words):
    # row_words: list of dicts with 'text' and 'x0'
    words_sorted = sorted(row_words, key=lambda w: w["x0"])
    raw = "".join(w["text"] for w in words_sorted)
    raw = re.sub(r"\s+", "", raw)
    # Insert spaces before capital letters after lowercase: "PanajiBusStand" -> "Panaji Bus Stand"
    spaced = re.sub(r"(?<=[a-z])([A-Z])", r" \1", raw)
    return spaced.strip()


def build_column_rows(page, y_tol=3.0):
    """
    Split words on a page into left/right columns, cluster into rows.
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

    for side in ("left", "right"):
        texts = []
        for row in rows[side]:
            txt = normalize_row_text(row["words"])
            if txt:
                texts.append(txt)
        rows[side] = texts

    return rows


# ========= TWO-COLUMN ROUTES (I,G,R,V) =========

def is_stop_two_col(line: str) -> bool:
    lw = line.lower()
    if lw.startswith("panaji smart"):
        return False
    if any(k in lw for k in UNWANTED_KEYWORDS):
        return False
    return True


def extract_stops_two_columns(pdf):
    """
    Left column = onward, right = return.
    Stop collecting when a row mentions 'timings'.
    IMPORTANT: we DO NOT dedupe, to keep final 'Panaji Bus Stand'.
    """
    onward = []
    ret = []

    for page in pdf.pages:
        cols = build_column_rows(page)
        left = cols["left"]
        right = cols["right"]

        for item in left:
            if "timings" in item.lower():
                break
            if is_stop_two_col(item):
                onward.append(item)

        for item in right:
            if "timings" in item.lower():
                break
            if is_stop_two_col(item):
                ret.append(item)

    return onward, ret


def extract_times_two_columns(pdf):
    """
    For each page, split into left/right columns and collect HH:MM.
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


def process_two_column_pdf(pdf_path: str, letter: str):
    print(f"  [2-COLUMN] {letter}")

    with pdfplumber.open(pdf_path) as pdf:
        onward_stops, return_stops = extract_stops_two_columns(pdf)
        onward_times, return_times = extract_times_two_columns(pdf)

    # stops
    onward_stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}1.csv")
    return_stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}2.csv")
    with open(onward_stops_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sequence", "stop_name"])
        for i, s in enumerate(onward_stops, 1):
            w.writerow([i, s])
    with open(return_stops_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sequence", "stop_name"])
        for i, s in enumerate(return_stops, 1):
            w.writerow([i, s])

    # times
    onward_times_file = os.path.join(OUTPUT_TIME_DIR, f"{letter}1_time.csv")
    return_times_file = os.path.join(OUTPUT_TIME_DIR, f"{letter}2_time.csv")
    with open(onward_times_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sequence", "time_hhmm"])
        for i, t in enumerate(onward_times, 1):
            w.writerow([i, t])
    with open(return_times_file, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["sequence", "time_hhmm"])
        for i, t in enumerate(return_times, 1):
            w.writerow([i, t])

    print(f"    -> {onward_stops_file}, {return_stops_file}")
    print(f"    -> {onward_times_file}, {return_times_file}")


# ========= BULLET / LOOP ROUTES (O, B, Y, …) =========

def extract_bullet_stops(all_lines):
    """
    Handles:
      - Loop-style: 'Stop Name (Loop)' ... 'Timings from'
      - Bullet-style: lines with '• A   • B' etc.
    We DO NOT dedupe stops (keep final Panaji Bus Stand).
    """
    full = "\n".join(all_lines).lower()
    has_bullets = any("•" in l for l in all_lines)
    has_two_dirs_hint = ("onward route" in full and "return route" in full) or \
                        ("onward" in full and "return" in full and "loop" not in full)

    onward, ret, loop = [], [], []

    if has_bullets:
        for line in all_lines:
            if "•" not in line:
                continue
            parts = [p.strip("• ").strip() for p in line.split("•") if p.strip()]
            cleaned = []
            for p in parts:
                pl = p.lower()
                if any(k in pl for k in ["stop name", "onward", "return", "route"]):
                    continue
                cleaned.append(p)
            if not cleaned:
                continue

            if has_two_dirs_hint and len(cleaned) >= 2:
                onward.append(cleaned[0])
                ret.append(cleaned[1])
            else:
                loop.extend(cleaned)
    else:
        # Loop-style 'Stop Name (Loop)' block
        start = end = None
        for i, line in enumerate(all_lines):
            low = line.lower()
            if "stop name" in low and start is None:
                start = i + 1
            if "timings from" in low and start is not None and end is None:
                end = i
        if start is not None:
            if end is None:
                end = len(all_lines)
            for line in all_lines[start:end]:
                s = line.strip()
                if not s:
                    continue
                low = s.lower()
                if any(k in low for k in ["stop name", "timings from"]):
                    continue
                loop.append(s)

    if onward or ret:
        return onward, ret
    else:
        return loop, []


def extract_bullet_times(all_lines, has_two_dirs: bool):
    """
    Use 'Timings from ...' headings.
    If two directions: first block -> onward, second -> return.
    Otherwise, all timings in one list.
    """
    indices = [i for i, l in enumerate(all_lines) if "timings from" in l.lower()]
    blocks = []

    for idx, start in enumerate(indices):
        end = indices[idx + 1] if idx + 1 < len(indices) else len(all_lines)
        times = []
        for line in all_lines[start + 1: end]:
            times.extend(TIME_RE.findall(line))
        if times:
            blocks.append(times)

    if has_two_dirs:
        if len(blocks) >= 2:
            return blocks[0], blocks[1]
        elif len(blocks) == 1:
            return blocks[0], blocks[0]
        else:
            return [], []
    else:
        merged = []
        for b in blocks:
            merged.extend(b)
        return merged, []


def process_bullet_pdf(pdf_path: str, letter: str):
    print(f"  [BULLET/TEXT] {letter}")

    with pdfplumber.open(pdf_path) as pdf:
        all_lines = []
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                all_lines.extend(l.strip() for l in text.split("\n") if l.strip())

    onward_stops, return_stops = extract_bullet_stops(all_lines)
    has_two_dirs = bool(return_stops)

    onward_times, return_times = extract_bullet_times(all_lines, has_two_dirs)

    if has_two_dirs:
        stops_file_on = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}1.csv")
        stops_file_ret = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}2.csv")
        time_file_on = os.path.join(OUTPUT_TIME_DIR, f"{letter}1_time.csv")
        time_file_ret = os.path.join(OUTPUT_TIME_DIR, f"{letter}2_time.csv")

        with open(stops_file_on, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["sequence", "stop_name"])
            for i, s in enumerate(onward_stops, 1):
                w.writerow([i, s])
        with open(stops_file_ret, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["sequence", "stop_name"])
            for i, s in enumerate(return_stops, 1):
                w.writerow([i, s])

        with open(time_file_on, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["sequence", "time_hhmm"])
            for i, t in enumerate(onward_times, 1):
                w.writerow([i, t])
        with open(time_file_ret, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["sequence", "time_hhmm"])
            for i, t in enumerate(return_times, 1):
                w.writerow([i, t])

        print(f"    -> {stops_file_on}, {stops_file_ret}")
        print(f"    -> {time_file_on}, {time_file_ret}")
    else:
        stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}.csv")
        time_file = os.path.join(OUTPUT_TIME_DIR, f"{letter}_time.csv")

        with open(stops_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["sequence", "stop_name"])
            for i, s in enumerate(onward_stops, 1):
                w.writerow([i, s])
        with open(time_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(["sequence", "time_hhmm"])
            for i, t in enumerate(onward_times, 1):
                w.writerow([i, t])

        print(f"    -> {stops_file}")
        print(f"    -> {time_file}")


# ========= MAIN =========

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

        print(f"\n=== Processing {fname} as route {letter} ===")

        # Simple rule: these colors are 2-column layouts
        if letter in {"I", "G", "R", "V"}:
            process_two_column_pdf(pdf_path, letter)
        else:
            process_bullet_pdf(pdf_path, letter)

    print("\nAll routes processed ✔")


if __name__ == "__main__":
    main()
