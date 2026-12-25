#!/usr/bin/env python3
"""
Rank students who, on the same question, both
  (a) appear in that question's weird-times list, and
  (b) appear in at least one pair in that question's high-matches file.

Per-question score = number of high-match pairs that include the student
                     (counted only when (a) and (b) both hold).
Total score        = sum of per-question scores.
Students who never meet both conditions on any question are left out.

Expected layout (folder names are matched case-insensitively):
    <root>/HW1/<anything with "weird" in the name>.txt
    <root>/HW1/fa26-hw1-sql-q1_high_matches.txt
    ...
    <root>/HW4/<anything with "weird" in the name>.txt
    <root>/HW4/mongodb-q1_high_matches.txt
    ...

Usage:
    python rank_students.py [root_dir] [--out-dir DIR]
root_dir defaults to the current directory. Outputs ranking.txt and
ranking_breakdown.txt.
"""

import argparse
import os
import re
import sys
from collections import defaultdict

QUESTIONS = [
    "FA26-HW1/fa26-hw1-sql-q1",
    "FA26-HW1/fa26-hw1-sql-q2",
    "FA26-HW1/fa26-hw1-sql-q3",
    "FA26-HW1/fa26-hw1-sql-q4",
    "FA26-HW1/fa26-hw1-sql-q5",
    "FA26-HW1/fa26-hw1-sql-q6",
    "FA26-HW1/fa26-hw1-sql-q7",
    "FA26-HW1/fa26-hw1-sql-q8",
    "FA26-HW1/fa26-hw1-sql-q9",
    "FA26-HW1/fa26-hw1-sql-q10",
    "FA26-HW1/fa26-hw1-sql-q11",
    "FA26-HW1/fa26-hw1-sql-q12",
    "FA26-HW1/fa26-hw1-sql-q13",
    "FA26-HW1/fa26-hw1-sql-q14",
    "FA26-HW1/fa26-hw1-sql-q15",
    "FA26-HW4/mongodb-q1",
    "FA26-HW4/mongodb-q2",
    "FA26-HW4/mongodb-q3",
    "FA26-HW4/mongodb-q4",
    "FA26-HW4/mongodb-q5",
    "FA26-HW4/mongodb-q6",
    "FA26-HW4/neo4j-q7",
    "FA26-HW4/neo4j-q8",
    "FA26-HW4/neo4j-q9",
    "FA26-HW4/neo4j-q10",
    "FA26-HW4/neo4j-q11",
    "FA26-HW4/neo4j-q12",
]

HEADER_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)\s*$")
WEIRD_LINE_RE = re.compile(r"^\s*([A-Za-z0-9_.]+)\s*:")
PAIR_RE = re.compile(r"^\s*([A-Za-z0-9_.]+)-([A-Za-z0-9_.]+)\s*:")


def warn(msg):
    print(f"WARNING: {msg}", file=sys.stderr)


def hw_folder_name(question):
    """'FA26-HW1/fa26-hw1-sql-q1' -> 'HW1'."""
    prefix = question.split("/")[0]          # FA26-HW1
    return prefix.split("-")[-1]             # HW1


def find_dir(root, name):
    """Find a subfolder of root whose name matches `name`, ignoring case."""
    for entry in os.listdir(root):
        path = os.path.join(root, entry)
        if os.path.isdir(path) and entry.lower() == name.lower():
            return path
    return None


def find_file(folder, filename):
    """Find a file in folder whose name matches `filename`, ignoring case."""
    for entry in os.listdir(folder):
        if entry.lower() == filename.lower():
            return os.path.join(folder, entry)
    return None


def parse_weird_times(path):
    """Return {question: set(netids)} from a weird-times file."""
    result = defaultdict(set)
    current = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            header = HEADER_RE.match(line)
            if header:
                current = header.group(1)
                continue
            m = WEIRD_LINE_RE.match(line)
            if m and current:
                result[current].add(m.group(1))
    return result


def parse_high_matches(path):
    """Return (set of unique pairs, number of duplicate pair lines)."""
    pairs = set()
    duplicates = 0
    in_pairs = False
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s.lower().startswith("flagged response pairs"):
                in_pairs = True
                continue
            if s.lower().startswith("netid frequency map"):
                break
            if not in_pairs or not s:
                continue
            m = PAIR_RE.match(s)
            if not m:
                continue
            a, b = m.group(1), m.group(2)
            if a == b:
                continue
            key = tuple(sorted((a, b)))
            if key in pairs:
                duplicates += 1
            pairs.add(key)
    return pairs, duplicates


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root", nargs="?", default=".",
                    help="folder that contains HW1/ and HW4/ (default: .)")
    ap.add_argument("--out-dir", default=None,
                    help="where to write the two output files (default: root)")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    out_dir = os.path.abspath(args.out_dir or root)

    # 1. Load weird times from every HW folder used by QUESTIONS.
    weird = defaultdict(set)
    for hw in sorted({hw_folder_name(q) for q in QUESTIONS}):
        folder = find_dir(root, hw)
        if folder is None:
            warn(f"folder '{hw}' not found under {root}; skipping it")
            continue
        weird_files = [os.path.join(folder, e) for e in sorted(os.listdir(folder))
                       if "weird" in e.lower() and os.path.isfile(os.path.join(folder, e))]
        if not weird_files:
            warn(f"no file with 'weird' in its name in {folder}")
        for wf in weird_files:
            for q, ids in parse_weird_times(wf).items():
                weird[q] |= ids

    # 2. For each question, score students on both lists.
    per_question = defaultdict(dict)   # netid -> {question: score}
    for q in QUESTIONS:
        folder = find_dir(root, hw_folder_name(q))
        if folder is None:
            continue
        short = q.split("/", 1)[1]
        match_path = find_file(folder, f"{short}_high_matches.txt")
        if match_path is None:
            warn(f"no high-matches file for {q} (expected {short}_high_matches.txt)")
            continue
        if q not in weird:
            warn(f"no weird-times section for {q}")
            continue

        pairs, dups = parse_high_matches(match_path)
        if dups:
            warn(f"{os.path.basename(match_path)}: {dups} duplicate pair line(s) counted once")

        match_counts = defaultdict(int)
        for a, b in pairs:
            match_counts[a] += 1
            match_counts[b] += 1

        for netid in weird[q]:
            if match_counts.get(netid, 0) > 0:
                per_question[netid][q] = match_counts[netid]

    # 3. Rank: highest total first, ties broken by NetID; tied totals share a rank.
    totals = {n: sum(qs.values()) for n, qs in per_question.items()}
    ordered = sorted(totals, key=lambda n: (-totals[n], n))

    ranks = {}
    prev_total, prev_rank = None, 0
    for i, n in enumerate(ordered, start=1):
        if totals[n] != prev_total:
            prev_rank, prev_total = i, totals[n]
        ranks[n] = prev_rank

    os.makedirs(out_dir, exist_ok=True)
    width = max((len(n) for n in ordered), default=5)

    with open(os.path.join(out_dir, "ranking.txt"), "w", encoding="utf-8") as f:
        f.write(f"{'Rank':<6}{'NetID':<{width + 2}}Score\n")
        for n in ordered:
            f.write(f"{ranks[n]:<6}{n:<{width + 2}}{totals[n]}\n")

    q_order = {q: i for i, q in enumerate(QUESTIONS)}
    with open(os.path.join(out_dir, "ranking_breakdown.txt"), "w", encoding="utf-8") as f:
        for n in ordered:
            qs = per_question[n]
            f.write(f"#{ranks[n]}  {n}  total: {totals[n]}  "
                    f"(flagged on {len(qs)} question{'s' if len(qs) != 1 else ''})\n")
            for q in sorted(qs, key=q_order.get):
                f.write(f"    {q:<32}{qs[q]}\n")
            f.write("\n")

    print(f"Scored {len(ordered)} students. Wrote ranking.txt and "
          f"ranking_breakdown.txt to {out_dir}")


if __name__ == "__main__":
    main()
