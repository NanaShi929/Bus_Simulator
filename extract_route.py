# # import os
# # import re
# # import csv
# # import pdfplumber

# # # -------- CONFIG --------
# # INPUT_DIR = "Route_PDF"     # folder with all route PDFs
# # OUTPUT_ROUTE_DIR = "Route_CSV"    # where CSVs will be saved
# # OUTPUT_TIME_DIR = "Route_Time"

# # os.makedirs(OUTPUT_ROUTE_DIR, exist_ok=True)
# # os.makedirs(OUTPUT_TIME_DIR, exist_ok=True)

# # TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")

# # HEADING_KEYWORDS = [
# #     "panaji smart city",
# #     "route",
# #     "onward",
# #     "return",
# #     "stop name",
# #     "timings from",
# # ]

# # # Map route color words to single-letter codes
# # COLOR_LETTER_MAP = {
# #     "blue": "B",
# #     "green": "G",
# #     "indigo": "I",
# #     "orange": "O",
# #     "red": "R",
# #     "violet": "V",
# #     "yellow": "Y",
# # }


# # def is_heading(text: str) -> bool:
# #     t = text.lower()
# #     return any(k in t for k in HEADING_KEYWORDS)


# # def get_route_letter(filename: str) -> str:
# #     """
# #     Get initial letter for file names: Blue -> B, Yellow -> Y, etc.
# #     Falls back to first letter of filename if no color word is found.
# #     """
# #     lower = filename.lower()
# #     for color, letter in COLOR_LETTER_MAP.items():
# #         if color in lower:
# #             return letter
# #     # fallback: first uppercase letter in name or 'R'
# #     for ch in filename:
# #         if ch.isalpha():
# #             return ch.upper()
# #     return "R"


# # # -------- TABLE-BASED STOP EXTRACTION --------
# # def extract_stops_from_tables(pdf):
# #     """
# #     For routes where stops are in table with two columns:
# #     left = onward, right = return.
# #     """
# #     onward, back = [], []

# #     for page in pdf.pages:
# #         try:
# #             tables = page.extract_tables()
# #         except Exception:
# #             tables = None

# #         if not tables:
# #             continue

# #         for table in tables:
# #             if not table:
# #                 continue

# #             for row in table:
# #                 if not row:
# #                     continue

# #                 # normalize row length
# #                 while len(row) < 2:
# #                     row.append("")

# #                 left = (row[0] or "").strip()
# #                 right = (row[1] or "").strip()

# #                 row_lower = " ".join((c or "").lower() for c in row)
# #                 # skip header rows like "Red Onward", "Red Return"
# #                 if "onward" in row_lower or "return" in row_lower:
# #                     continue
# #                 if is_heading(left) and is_heading(right):
# #                     continue

# #                 if left and not is_heading(left):
# #                     onward.append(left)
# #                 if right and not is_heading(right):
# #                     back.append(right)

# #     return onward, back


# # # -------- TEXT-BASED STOP EXTRACTION --------
# # def extract_stops_from_text(all_lines, has_return):
# #     """
# #     Fallback for routes formatted mostly as text:
# #     - Uses '•' bullets if present
# #     - Else uses 'Stop Name' → 'Timings from' block
# #     """
# #     onward, back, loop = [], [], []

# #     # bullet-based stops (e.g. "• A   • B")
# #     any_bullets = any("•" in line for line in all_lines)
# #     if any_bullets:
# #         for line in all_lines:
# #             if "•" not in line:
# #                 continue

# #             items = [p.strip("• ").strip() for p in line.split("•") if p.strip()]
# #             items = [p for p in items if not is_heading(p)]
# #             if not items:
# #                 continue

# #             if has_return and len(items) >= 2:
# #                 onward.append(items[0])
# #                 back.append(items[1])
# #             else:
# #                 loop.extend(items)

# #     # sequential block between "Stop Name" and "Timings from"
# #     if not onward and not back and not loop:
# #         start, end = None, None
# #         for i, line in enumerate(all_lines):
# #             if "stop name" in line.lower() and start is None:
# #                 start = i + 1
# #             if "timings from" in line.lower() and start is not None and end is None:
# #                 end = i

# #         if start is not None:
# #             if end is None:
# #                 end = len(all_lines)

# #             for line in all_lines[start:end]:
# #                 line = line.strip()
# #                 if not line or is_heading(line):
# #                     continue
# #                 loop.append(line)

# #     if has_return:
# #         return onward, back
# #     else:
# #         return loop, []


# # # -------- TIMINGS EXTRACTION --------
# # def extract_timings_blocks(all_lines):
# #     """
# #     Find each 'Timings from ...' block and collect times underneath.
# #     Returns list of (heading_line, [times]).
# #     """
# #     blocks = []
# #     indices = []

# #     for i, line in enumerate(all_lines):
# #         if "timings from" in line.lower():
# #             indices.append(i)

# #     if not indices:
# #         return blocks

# #     for b_i, start in enumerate(indices):
# #         end = indices[b_i + 1] if b_i + 1 < len(indices) else len(all_lines)
# #         heading = all_lines[start].strip()
# #         origin_label = heading

# #         times = []
# #         for line in all_lines[start + 1:end]:
# #             found = TIME_RE.findall(line)
# #             times.extend(found)

# #         if times:
# #             blocks.append((origin_label, times))

# #     return blocks


# # # -------- PROCESS A SINGLE PDF --------
# # def process_pdf(pdf_path):
# #     filename = os.path.basename(pdf_path)
# #     route_id = os.path.splitext(filename)[0]   # e.g. Panaji-Smart-City-Blue-Route-2
# #     letter = get_route_letter(filename)

# #     print(f"\n=== Processing {filename} (route code {letter}) ===")

# #     with pdfplumber.open(pdf_path) as pdf:
# #         all_lines = []
# #         for page in pdf.pages:
# #             text = page.extract_text()
# #             if not text:
# #                 continue
# #             lines = [l.strip() for l in text.split("\n") if l.strip()]
# #             all_lines.extend(lines)

# #         full_text_lower = "\n".join(all_lines).lower()
# #         has_return_word = "return" in full_text_lower

# #         # 1) try table-based
# #         onward_stops, return_stops = extract_stops_from_tables(pdf)

# #     # 2) fallback to text-based if tables gave nothing
# #     if not onward_stops and not return_stops:
# #         onward_stops, return_stops = extract_stops_from_text(all_lines, has_return_word)

# #     # ---- TIMINGS ----
# #     timing_blocks = extract_timings_blocks(all_lines)

# #     # For onward+return routes:
# #     #   - first timing block => onward
# #     #   - second timing block => return
# #     # For loop/single-direction: all timings together
# #     onward_times = []
# #     return_times = []

# #     if return_stops:
# #         if len(timing_blocks) >= 1:
# #             onward_times = timing_blocks[0][1]
# #         if len(timing_blocks) >= 2:
# #             return_times = timing_blocks[1][1]
# #     else:
# #         # combine all timing blocks into one list
# #         for _, tlist in timing_blocks:
# #             onward_times.extend(tlist)

# #     # ---- WRITE CSV FILES ----
# #     if return_stops:
# #         # Two different buses: e.g. Y1/Y2
# #         stops_file_onward = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}1.csv")
# #         stops_file_return = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}2.csv")
# #         time_file_onward = os.path.join(OUTPUT_TIME_DIR , f"{letter}1_time.csv")
# #         time_file_return = os.path.join(OUTPUT_TIME_DIR , f"{letter}2_time.csv")

# #         # Stops onward
# #         with open(stops_file_onward, "w", newline="", encoding="utf-8") as f:
# #             w = csv.writer(f)
# #             w.writerow(["sequence", "stop_name"])
# #             for seq, stop in enumerate(onward_stops, start=1):
# #                 w.writerow([seq, stop])

# #         # Stops return
# #         with open(stops_file_return, "w", newline="", encoding="utf-8") as f:
# #             w = csv.writer(f)
# #             w.writerow(["sequence", "stop_name"])
# #             for seq, stop in enumerate(return_stops, start=1):
# #                 w.writerow([seq, stop])

# #         # Times onward
# #         with open(time_file_onward, "w", newline="", encoding="utf-8") as f:
# #             w = csv.writer(f)
# #             w.writerow(["sequence", "time_hhmm"])
# #             for seq, t in enumerate(onward_times, start=1):
# #                 w.writerow([seq, t])

# #         # Times return
# #         with open(time_file_return, "w", newline="", encoding="utf-8") as f:
# #             w = csv.writer(f)
# #             w.writerow(["sequence", "time_hhmm"])
# #             for seq, t in enumerate(return_times, start=1):
# #                 w.writerow([seq, t])

# #         print(f"  → {stops_file_onward}, {stops_file_return}")
# #         print(f"  → {time_file_onward}, {time_file_return}")

# #     else:
# #         # Single route / loop: e.g. B.csv, B_time.csv
# #         stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}.csv")
# #         time_file = os.path.join(OUTPUT_TIME_DIR , f"{letter}_time.csv")

# #         with open(stops_file, "w", newline="", encoding="utf-8") as f:
# #             w = csv.writer(f)
# #             w.writerow(["sequence", "stop_name"])
# #             for seq, stop in enumerate(onward_stops, start=1):
# #                 w.writerow([seq, stop])

# #         with open(time_file, "w", newline="", encoding="utf-8") as f:
# #             w = csv.writer(f)
# #             w.writerow(["sequence", "time_hhmm"])
# #             for seq, t in enumerate(onward_times, start=1):
# #                 w.writerow([seq, t])

# #         print(f"  → {stops_file}")
# #         print(f"  → {time_file}")


# # # -------- MAIN --------
# # def main():
# #     pdf_files = [
# #         os.path.join(INPUT_DIR, f)
# #         for f in os.listdir(INPUT_DIR)
# #         if f.lower().endswith(".pdf")
# #     ]

# #     if not pdf_files:
# #         print(f"No PDFs found in {INPUT_DIR}")
# #         return

# #     for pdf_path in sorted(pdf_files):
# #         process_pdf(pdf_path)

# #     print("\nAll routes processed!")


# # if __name__ == "__main__":
# #     main()
# import os
# import re
# import csv
# import pdfplumber

# # -------- CONFIG --------
# INPUT_DIR = "Route_PDF"     # folder with all route PDFs
# OUTPUT_ROUTE_DIR = "Route_CSV"    # where CSVs will be saved
# OUTPUT_TIME_DIR = "Route_Time"

# os.makedirs(OUTPUT_ROUTE_DIR, exist_ok=True)
# os.makedirs(OUTPUT_TIME_DIR, exist_ok=True)

# TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")

# HEADING_KEYWORDS = [
#     "panaji smart city",
#     "route",
#     "onward",
#     "return",
#     "stop name",
#     "timings from",
# ]

# # Map route color words to single-letter codes
# COLOR_LETTER_MAP = {
#     "blue": "B",
#     "green": "G",
#     "indigo": "I",
#     "orange": "O",
#     "red": "R",
#     "violet": "V",
#     "yellow": "Y",
# }


# def is_heading(text: str) -> bool:
#     t = text.lower()
#     return any(k in t for k in HEADING_KEYWORDS)


# def get_route_letter(filename: str) -> str:
#     """
#     Get initial letter for file names: Blue -> B, Yellow -> Y, etc.
#     Falls back to first letter of filename if no color word is found.
#     """
#     lower = filename.lower()
#     for color, letter in COLOR_LETTER_MAP.items():
#         if color in lower:
#             return letter
#     # fallback: first uppercase letter in name or 'R'
#     for ch in filename:
#         if ch.isalpha():
#             return ch.upper()
#     return "R"


# # -------- TABLE-BASED STOP EXTRACTION --------
# def extract_stops_from_tables(pdf, full_text_lower):
#     """
#     For routes where stops are in table with two columns:
#     left = onward, right = return.

#     We ONLY use this when the PDF clearly has both 'Onward Route'
#     and 'Return Route' headings, to avoid mixing for random tables.
#     """
#     # CHANGED: only trust tables if both "onward route" and "return route" are present
#     if "onward route" not in full_text_lower or "return route" not in full_text_lower:
#         return [], []

#     onward, back = [], []

#     for page in pdf.pages:
#         try:
#             tables = page.extract_tables()
#         except Exception:
#             tables = None

#         if not tables:
#             continue

#         for table in tables:
#             if not table:
#                 continue

#             for row in table:
#                 if not row:
#                     continue

#                 # normalize row length
#                 while len(row) < 2:
#                     row.append("")

#                 left = (row[0] or "").strip()
#                 right = (row[1] or "").strip()

#                 row_lower = " ".join((c or "").lower() for c in row)
#                 # skip header rows like "Red Onward Route", "Red Return Route"
#                 if "onward" in row_lower and "route" in row_lower:
#                     continue
#                 if "return" in row_lower and "route" in row_lower:
#                     continue

#                 if is_heading(left) and is_heading(right):
#                     continue

#                 if left and not is_heading(left):
#                     onward.append(left)
#                 if right and not is_heading(right):
#                     back.append(right)

#     return onward, back


# # -------- TEXT-BASED STOP EXTRACTION --------
# def extract_stops_from_text(all_lines, has_return):
#     """
#     Fallback for routes formatted mostly as text:
#     - Uses '•' bullets if present
#     - Else uses 'Stop Name' → 'Timings from' block
#     """
#     onward, back, loop = [], [], []

#     # bullet-based stops (e.g. "• A   • B")
#     any_bullets = any("•" in line for line in all_lines)
#     if any_bullets:
#         for line in all_lines:
#             if "•" not in line:
#                 continue

#             items = [p.strip("• ").strip() for p in line.split("•") if p.strip()]
#             items = [p for p in items if not is_heading(p)]
#             if not items:
#                 continue

#             if has_return and len(items) >= 2:
#                 onward.append(items[0])
#                 back.append(items[1])
#             else:
#                 loop.extend(items)

#     # sequential block between "Stop Name" and "Timings from"
#     if not onward and not back and not loop:
#         start, end = None, None
#         for i, line in enumerate(all_lines):
#             if "stop name" in line.lower() and start is None:
#                 start = i + 1
#             if "timings from" in line.lower() and start is not None and end is None:
#                 end = i

#         if start is not None:
#             if end is None:
#                 end = len(all_lines)

#             for line in all_lines[start:end]:
#                 line = line.strip()
#                 if not line or is_heading(line):
#                     continue
#                 loop.append(line)

#     if has_return:
#         return onward, back
#     else:
#         return loop, []


# # -------- TIMINGS EXTRACTION --------
# def extract_timings_blocks(all_lines):
#     """
#     Find each 'Timings from ...' block and collect times underneath.
#     Returns list of (heading_line, [times]).
#     """
#     blocks = []
#     indices = []

#     for i, line in enumerate(all_lines):
#         if "timings from" in line.lower():
#             indices.append(i)

#     if not indices:
#         return blocks

#     for b_i, start in enumerate(indices):
#         end = indices[b_i + 1] if b_i + 1 < len(indices) else len(all_lines)
#         heading = all_lines[start].strip()
#         origin_label = heading

#         times = []
#         for line in all_lines[start + 1:end]:
#             found = TIME_RE.findall(line)
#             times.extend(found)

#         if times:
#             blocks.append((origin_label, times))

#     return blocks


# # -------- PROCESS A SINGLE PDF --------
# def process_pdf(pdf_path):
#     filename = os.path.basename(pdf_path)
#     route_id = os.path.splitext(filename)[0]   # e.g. Panaji-Smart-City-Blue-Route-2
#     letter = get_route_letter(filename)

#     print(f"\n=== Processing {filename} (route code {letter}) ===")

#     with pdfplumber.open(pdf_path) as pdf:
#         all_lines = []
#         for page in pdf.pages:
#             text = page.extract_text()
#             if not text:
#                 continue
#             lines = [l.strip() for l in text.split("\n") if l.strip()]
#             all_lines.extend(lines)

#         full_text_lower = "\n".join(all_lines).lower()
#         has_return_word = "return" in full_text_lower

#         # 1) try table-based (ONLY when we really have onward+return headings)
#         onward_stops, return_stops = extract_stops_from_tables(pdf, full_text_lower)

#     # 2) fallback to text-based if tables gave nothing
#     if not onward_stops and not return_stops:
#         onward_stops, return_stops = extract_stops_from_text(all_lines, has_return_word)

#     # ---- TIMINGS ----
#     timing_blocks = extract_timings_blocks(all_lines)

#     # For onward+return routes:
#     #   - first timing block => onward
#     #   - second timing block => return
#     #   - if only ONE block but two directions => assume same timings both ways (can change)
#     # For loop/single-direction: all timings together
#     onward_times = []
#     return_times = []

#     if return_stops:
#         if len(timing_blocks) >= 2:
#             onward_times = timing_blocks[0][1]
#             return_times = timing_blocks[1][1]
#         elif len(timing_blocks) == 1:
#             # CHANGED: if only one timing block but two directions,
#             # use same schedule for both (better than merging into one file)
#             onward_times = timing_blocks[0][1]
#             return_times = timing_blocks[0][1]
#         else:
#             onward_times = []
#             return_times = []
#     else:
#         # combine all timing blocks into one list
#         for _, tlist in timing_blocks:
#             onward_times.extend(tlist)

#     # ---- WRITE CSV FILES ----
#     if return_stops:
#         # Two different buses: e.g. Y1/Y2
#         stops_file_onward = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}1.csv")
#         stops_file_return = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}2.csv")
#         time_file_onward = os.path.join(OUTPUT_TIME_DIR, f"{letter}1_time.csv")
#         time_file_return = os.path.join(OUTPUT_TIME_DIR, f"{letter}2_time.csv")

#         # Stops onward
#         with open(stops_file_onward, "w", newline="", encoding="utf-8") as f:
#             w = csv.writer(f)
#             w.writerow(["sequence", "stop_name"])
#             for seq, stop in enumerate(onward_stops, start=1):
#                 w.writerow([seq, stop])

#         # Stops return
#         with open(stops_file_return, "w", newline="", encoding="utf-8") as f:
#             w = csv.writer(f)
#             w.writerow(["sequence", "stop_name"])
#             for seq, stop in enumerate(return_stops, start=1):
#                 w.writerow([seq, stop])

#         # Times onward
#         with open(time_file_onward, "w", newline="", encoding="utf-8") as f:
#             w = csv.writer(f)
#             w.writerow(["sequence", "time_hhmm"])
#             for seq, t in enumerate(onward_times, start=1):
#                 w.writerow([seq, t])

#         # Times return
#         with open(time_file_return, "w", newline="", encoding="utf-8") as f:
#             w = csv.writer(f)
#             w.writerow(["sequence", "time_hhmm"])
#             for seq, t in enumerate(return_times, start=1):
#                 w.writerow([seq, t])

#         print(f"  → {stops_file_onward}, {stops_file_return}")
#         print(f"  → {time_file_onward}, {time_file_return}")

#     else:
#         # Single route / loop: e.g. B.csv, B_time.csv
#         stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}.csv")
#         time_file = os.path.join(OUTPUT_TIME_DIR, f"{letter}_time.csv")

#         with open(stops_file, "w", newline="", encoding="utf-8") as f:
#             w = csv.writer(f)
#             w.writerow(["sequence", "stop_name"])
#             for seq, stop in enumerate(onward_stops, start=1):
#                 w.writerow([seq, stop])

#         with open(time_file, "w", newline="", encoding="utf-8") as f:
#             w = csv.writer(f)
#             w.writerow(["sequence", "time_hhmm"])
#             for seq, t in enumerate(onward_times, start=1):
#                 w.writerow([seq, t])

#         print(f"  → {stops_file}")
#         print(f"  → {time_file}")


# # -------- MAIN --------
# def main():
#     pdf_files = [
#         os.path.join(INPUT_DIR, f)
#         for f in os.listdir(INPUT_DIR)
#         if f.lower().endswith(".pdf")
#     ]

#     if not pdf_files:
#         print(f"No PDFs found in {INPUT_DIR}")
#         return

#     for pdf_path in sorted(pdf_files):
#         process_pdf(pdf_path)

#     print("\nAll routes processed!")


# if __name__ == "__main__":
#     main()
import os
import re
import csv
import pdfplumber

# -------- CONFIG --------
INPUT_DIR = "Route_PDF"     # folder with all route PDFs
OUTPUT_ROUTE_DIR = "Route_CSV"    # where CSVs will be saved
OUTPUT_TIME_DIR = "Route_Time"

os.makedirs(OUTPUT_ROUTE_DIR, exist_ok=True)
os.makedirs(OUTPUT_TIME_DIR, exist_ok=True)

TIME_RE = re.compile(r"\b\d{1,2}:\d{2}\b")

HEADING_KEYWORDS = [
    "panaji smart city",
    "route",
    "onward",
    "return",
    "stop name",
    "timings from",
]

# Map route color words to single-letter codes
COLOR_LETTER_MAP = {
    "blue": "B",
    "green": "G",
    "indigo": "I",
    "orange": "O",
    "red": "R",
    "violet": "V",
    "yellow": "Y",
}


def is_heading(text: str) -> bool:
    t = text.lower()
    return any(k in t for k in HEADING_KEYWORDS)


def get_route_letter(filename: str) -> str:
    """
    Get initial letter for file names: Blue -> B, Yellow -> Y, etc.
    Falls back to first letter of filename if no color word is found.
    """
    lower = filename.lower()
    for color, letter in COLOR_LETTER_MAP.items():
        if color in lower:
            return letter
    # fallback: first uppercase letter in name or 'R'
    for ch in filename:
        if ch.isalpha():
            return ch.upper()
    return "R"


# -------- TABLE-BASED STOP EXTRACTION --------
def extract_stops_from_tables(pdf, full_text_lower):
    """
    For routes where stops are in table with two columns:
    left = onward, right = return.

    >>> CHANGED: Only use this when both the words 'onward'
    and 'return' appear somewhere in the PDF text, to avoid
    treating every random 2-column table as two directions.
    """
    if ("onward" not in full_text_lower) or ("return" not in full_text_lower):
        return [], []

    onward, back = [], []

    for page in pdf.pages:
        try:
            tables = page.extract_tables()
        except Exception:
            tables = None

        if not tables:
            continue

        for table in tables:
            if not table:
                continue

            for row in table:
                if not row:
                    continue

                # normalize row length
                while len(row) < 2:
                    row.append("")

                left = (row[0] or "").strip()
                right = (row[1] or "").strip()

                row_lower = " ".join((c or "").lower() for c in row)
                # skip header rows like "Red Onward", "Red Return"
                if "onward" in row_lower and "route" in row_lower:
                    continue
                if "return" in row_lower and "route" in row_lower:
                    continue
                if is_heading(left) and is_heading(right):
                    continue

                if left and not is_heading(left):
                    onward.append(left)
                if right and not is_heading(right):
                    back.append(right)

    return onward, back


# -------- TEXT-BASED STOP EXTRACTION --------
def extract_stops_from_text(all_lines, has_return):
    """
    Fallback for routes formatted mostly as text:
    - Uses '•' bullets if present
    - Else uses 'Stop Name' → 'Timings from' block
    """
    onward, back, loop = [], [], []

    # bullet-based stops (e.g. "• A   • B")
    any_bullets = any("•" in line for line in all_lines)
    if any_bullets:
        for line in all_lines:
            if "•" not in line:
                continue

            items = [p.strip("• ").strip() for p in line.split("•") if p.strip()]
            items = [p for p in items if not is_heading(p)]
            if not items:
                continue

            if has_return and len(items) >= 2:
                onward.append(items[0])
                back.append(items[1])
            else:
                loop.extend(items)

    # sequential block between "Stop Name" and "Timings from"
    if not onward and not back and not loop:
        start, end = None, None
        for i, line in enumerate(all_lines):
            if "stop name" in line.lower() and start is None:
                start = i + 1
            if "timings from" in line.lower() and start is not None and end is None:
                end = i

        if start is not None:
            if end is None:
                end = len(all_lines)

            for line in all_lines[start:end]:
                line = line.strip()
                if not line or is_heading(line):
                    continue
                loop.append(line)

    if has_return:
        return onward, back
    else:
        return loop, []


# -------- TIMINGS EXTRACTION --------
def extract_timings_blocks(all_lines):
    """
    Find each 'Timings from ...' block and collect times underneath.
    Returns list of (heading_line, [times]).
    """
    blocks = []
    indices = []

    for i, line in enumerate(all_lines):
        if "timings from" in line.lower():
            indices.append(i)

    if not indices:
        return blocks

    for b_i, start in enumerate(indices):
        end = indices[b_i + 1] if b_i + 1 < len(indices) else len(all_lines)
        heading = all_lines[start].strip()
        origin_label = heading

        times = []
        for line in all_lines[start + 1:end]:
            found = TIME_RE.findall(line)
            times.extend(found)

        if times:
            blocks.append((origin_label, times))

    return blocks


# -------- PROCESS A SINGLE PDF --------
def process_pdf(pdf_path):
    filename = os.path.basename(pdf_path)
    route_id = os.path.splitext(filename)[0]   # e.g. Panaji-Smart-City-Blue-Route-2
    letter = get_route_letter(filename)

    print(f"\n=== Processing {filename} (route code {letter}) ===")

    with pdfplumber.open(pdf_path) as pdf:
        all_lines = []
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue
            lines = [l.strip() for l in text.split("\n") if l.strip()]
            all_lines.extend(lines)

        full_text_lower = "\n".join(all_lines).lower()
        # this just says "the word 'return' appears somewhere"
        has_return_word = "return" in full_text_lower

        # 1) try table-based (ONLY when we really have onward + return words)
        onward_stops, return_stops = extract_stops_from_tables(pdf, full_text_lower)

    # 2) fallback to text-based if tables gave nothing
    if not onward_stops and not return_stops:
        onward_stops, return_stops = extract_stops_from_text(all_lines, has_return_word)

    # ---- TIMINGS ----
    timing_blocks = extract_timings_blocks(all_lines)

    # For onward+return routes:
    #   - first timing block => onward
    #   - second timing block => return
    #   - if only ONE block but two directions => use same schedule for both
    # For loop/single-direction: all timings together
    onward_times = []
    return_times = []

    if return_stops:
        if len(timing_blocks) >= 2:
            onward_times = timing_blocks[0][1]
            return_times = timing_blocks[1][1]
        elif len(timing_blocks) == 1:
            # >>> CHANGED: duplicate same timings for both directions
            onward_times = timing_blocks[0][1]
            return_times = timing_blocks[0][1]
        else:
            onward_times = []
            return_times = []
    else:
        # combine all timing blocks into one list
        for _, tlist in timing_blocks:
            onward_times.extend(tlist)

    # ---- WRITE CSV FILES ----
    if return_stops:
        # Two different buses: e.g. Y1/Y2
        stops_file_onward = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}1.csv")
        stops_file_return = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}2.csv")
        time_file_onward = os.path.join(OUTPUT_TIME_DIR, f"{letter}1_time.csv")
        time_file_return = os.path.join(OUTPUT_TIME_DIR, f"{letter}2_time.csv")

        # Stops onward
        with open(stops_file_onward, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["sequence", "stop_name"])
            for seq, stop in enumerate(onward_stops, start=1):
                w.writerow([seq, stop])

        # Stops return
        with open(stops_file_return, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["sequence", "stop_name"])
            for seq, stop in enumerate(return_stops, start=1):
                w.writerow([seq, stop])

        # Times onward
        with open(time_file_onward, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["sequence", "time_hhmm"])
            for seq, t in enumerate(onward_times, start=1):
                w.writerow([seq, t])

        # Times return
        with open(time_file_return, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["sequence", "time_hhmm"])
            for seq, t in enumerate(return_times, start=1):
                w.writerow([seq, t])

        print(f"  → {stops_file_onward}, {stops_file_return}")
        print(f"  → {time_file_onward}, {time_file_return}")

    else:
        # Single route / loop: e.g. B.csv, B_time.csv
        stops_file = os.path.join(OUTPUT_ROUTE_DIR, f"{letter}.csv")
        time_file = os.path.join(OUTPUT_TIME_DIR, f"{letter}_time.csv")

        with open(stops_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["sequence", "stop_name"])
            for seq, stop in enumerate(onward_stops, start=1):
                w.writerow([seq, stop])

        with open(time_file, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["sequence", "time_hhmm"])
            for seq, t in enumerate(onward_times, start=1):
                w.writerow([seq, t])

        print(f"  → {stops_file}")
        print(f"  → {time_file}")


# -------- MAIN --------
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

    print("\nAll routes processed!")


if __name__ == "__main__":
    main()
