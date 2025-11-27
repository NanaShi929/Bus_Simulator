# import os
# import re
# import csv
# import pdfplumber

# # ========= CONFIG =========
# PDF_FILE = r"Route_PDF/Panaji-Smart-City-Indigo-Route-2.pdf"  # <-- change per route
# LETTER = "I"  # I=Indigo, G=Green, R=Red, V=Violet etc

# OUTPUT_ROUTE_DIR = "Route_CSV"
# OUTPUT_TIME_DIR = "Route_Time"

# os.makedirs(OUTPUT_ROUTE_DIR, exist_ok=True)
# os.makedirs(OUTPUT_TIME_DIR, exist_ok=True)

# TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")


# UNWANTED_KEYWORDS = [
#     "route", "onward", "return", "city", "timings"
# ]


# def normalize_row_text(row_words):
#     w_sorted = sorted(row_words, key=lambda w: w["x0"])
#     raw = "".join(w["text"] for w in w_sorted)
#     raw = re.sub(r"\s+", "", raw)
#     spaced = re.sub(r"(?<=[a-z])([A-Z])", r" \1", raw)
#     return spaced.strip()


# def build_column_rows(page, y_tol=3.0):
#     words = page.extract_words(extra_attrs=["x0", "x1", "top"])
#     if not words:
#         return {"left": [], "right": []}

#     mid_x = page.width / 2
#     rows = {"left": [], "right": []}
#     words_sorted = sorted(words, key=lambda w: w["top"])

#     for w in words_sorted:
#         cx = (w["x0"] + w["x1"]) / 2
#         side = "left" if cx < mid_x else "right"
#         placed = False

#         for row in rows[side]:
#             if abs(w["top"] - row["top"]) <= y_tol:
#                 row["words"].append(w)
#                 placed = True
#                 break

#         if not placed:
#             rows[side].append({"top": w["top"], "words": [w]})

#     for side in ("left", "right"):
#         cleaned = []
#         for row in rows[side]:
#             txt = normalize_row_text(row["words"])
#             if txt:
#                 cleaned.append(txt)
#         rows[side] = cleaned

#     return rows

# def is_stop(line):
#     lw = line.lower()

#     # explicit heading pattern like "Panaji Smart C..."
#     if lw.startswith("panaji smart"):
#         return False

#     if any(k in lw for k in UNWANTED_KEYWORDS):
#         return False

#     return True


# def extract_stops_two_columns(pdf):
#     onward = []
#     ret = []

#     for page in pdf.pages:
#         cols = build_column_rows(page)
#         left = cols["left"]
#         right = cols["right"]

#         # stop reading as soon as timings begins
#         for item in left:
#             if "timings" in item.lower():
#                 break
#             if is_stop(item):
#                 onward.append(item)

#         for item in right:
#             if "timings" in item.lower():
#                 break
#             if is_stop(item):
#                 ret.append(item)

#     # dedupe preserving order
#     def uniq(lst):
#         seen = set()
#         res = []
#         for x in lst:
#             if x not in seen:
#                 seen.add(x)
#                 res.append(x)
#         return res

#     return uniq(onward), uniq(ret)


# def extract_timings(all_lines):
#     """
#     Find each 'Timings from ...' block and collect times.

#     For Indigo-style:
#       - Heading with 'Panaji Bus Stand' -> onward (I1)
#       - Heading with 'Cujira'           -> return (I2)

#     If one of them is missing, we fall back to the first/second block.
#     """
#     blocks = []  # list of (heading_lower, [times])
#     indices = [i for i, l in enumerate(all_lines) if "timings from" in l.lower()]

#     for idx, start in enumerate(indices):
#         end = indices[idx + 1] if idx + 1 < len(indices) else len(all_lines)
#         heading = all_lines[start].strip().lower()
#         times = []
#         for line in all_lines[start + 1 : end]:
#             times.extend(TIME_RE.findall(line))
#         if times:
#             blocks.append((heading, times))

#     onward_times = []
#     return_times = []

#     # try to pick explicitly by heading text
#     for heading, times in blocks:
#         if "panaji bus stand" in heading:
#             onward_times = times
#         elif "cujira" in heading:
#             return_times = times

#     # fallbacks if not found clearly
#     if not onward_times and blocks:
#         onward_times = blocks[0][1]
#     if not return_times:
#         if len(blocks) >= 2:
#             # any block that isn't exactly the onward block
#             for heading, times in blocks:
#                 if times is not onward_times:
#                     return_times = times
#                     break
#         if not return_times:
#             # still nothing? just mirror onward
#             return_times = onward_times

#     return onward_times, return_times

# def main():
#     print(f"\n=== Extracting 2-column route: {LETTER} from {PDF_FILE} ===")

#     with pdfplumber.open(PDF_FILE) as pdf:
#         # STOPS
#         onward_stops, return_stops = extract_stops_two_columns(pdf)

#         # TEXT for timings
#         all_lines = []
#         for page in pdf.pages:
#             txt = page.extract_text()
#             if txt:
#                 all_lines.extend(l.strip() for l in txt.split("\n"))

#     onward_times, return_times = extract_timings(all_lines)

#     # ---------- Write CSV ----------
#     with open(f"{OUTPUT_ROUTE_DIR}/{LETTER}1.csv", "w", newline="", encoding="utf-8") as f:
#         w = csv.writer(f)
#         w.writerow(["sequence", "stop_name"])
#         for i, stop in enumerate(onward_stops, 1):
#             w.writerow([i, stop])

#     with open(f"{OUTPUT_ROUTE_DIR}/{LETTER}2.csv", "w", newline="", encoding="utf-8") as f:
#         w = csv.writer(f)
#         w.writerow(["sequence", "stop_name"])
#         for i, stop in enumerate(return_stops, 1):
#             w.writerow([i, stop])

#     with open(f"{OUTPUT_TIME_DIR}/{LETTER}1_time.csv", "w", newline="", encoding="utf-8") as f:
#         w = csv.writer(f)
#         w.writerow(["sequence", "time_hhmm"])
#         for i, t in enumerate(onward_times, 1):
#             w.writerow([i, t])

#     with open(f"{OUTPUT_TIME_DIR}/{LETTER}2_time.csv", "w", newline="", encoding="utf-8") as f:
#         w = csv.writer(f)
#         w.writerow(["sequence", "time_hhmm"])
#         for i, t in enumerate(return_times, 1):
#             w.writerow([i, t])

#     print("\nDone ✔")
#     print(f"→ Route_CSV/{LETTER}1.csv (onward stops)")
#     print(f"→ Route_CSV/{LETTER}2.csv (return stops)")
#     print(f"→ Route_Time/{LETTER}1_time.csv")
#     print(f"→ Route_Time/{LETTER}2_time.csv")


# if __name__ == "__main__":
#     main()
import os
import re
import csv
import pdfplumber

# ========= CONFIG =========
# PDF_FILE = r"Route_PDF/Panaji-Smart-City-Indigo-Route-2.pdf"  # <-- change per route
# LETTER = "I"  # I=Indigo, G=Green, R=Red, V=Violet etc
PDF_FILE = r"Route_PDF/Panaji-Smart-City-Red-Route-2.pdf"  # <-- change per route
LETTER = "R"  # I=Indigo, G=Green, R=Red, V=Violet etc

OUTPUT_ROUTE_DIR = "Route_CSV"
OUTPUT_TIME_DIR = "Route_Time"

os.makedirs(OUTPUT_ROUTE_DIR, exist_ok=True)
os.makedirs(OUTPUT_TIME_DIR, exist_ok=True)

TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")

UNWANTED_KEYWORDS = [
    "route", "onward", "return", "city", "timings"
]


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
    """
    onward = []
    ret = []

    for page in pdf.pages:
        cols = build_column_rows(page)
        left_lines = cols["left"]
        right_lines = cols["right"]

        for item in left_lines:
            if "timings" in item.lower():
                break
            if is_stop(item):
                onward.append(item)

        for item in right_lines:
            if "timings" in item.lower():
                break
            if is_stop(item):
                ret.append(item)

    # dedupe while preserving order
    def uniq(seq):
        seen = set()
        out = []
        for x in seq:
            if x not in seen:
                seen.add(x)
                out.append(x)
        return out

    return uniq(onward), uniq(ret)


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


def main():
    print(f"\n=== Extracting 2-column route: {LETTER} from {PDF_FILE} ===")

    with pdfplumber.open(PDF_FILE) as pdf:
        onward_stops, return_stops = extract_stops_two_columns(pdf)
        onward_times, return_times = extract_times_two_columns(pdf)

    if not onward_stops and not return_stops:
        print("WARNING: no stops extracted – check PDF_FILE and LETTER.")
        return

    # ----- write stops -----
    onward_stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{LETTER}1.csv")
    return_stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{LETTER}2.csv")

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
    onward_times_file = os.path.join(OUTPUT_TIME_DIR, f"{LETTER}1_time.csv")
    return_times_file = os.path.join(OUTPUT_TIME_DIR, f"{LETTER}2_time.csv")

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

    print("\nDone ✔")
    print(f"→ {onward_stops_file} (onward stops)")
    print(f"→ {return_stops_file} (return stops)")
    print(f"→ {onward_times_file} (onward times)")
    print(f"→ {return_times_file} (return times)")


if __name__ == "__main__":
    main()
