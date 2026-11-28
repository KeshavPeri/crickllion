#!/usr/bin/env python3
"""Validate puzzle banks and build a deterministic six-question daily schedule."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_START = dt.date(2026, 11, 28)
QUESTIONS_PER_DAY = 6
STRICT_MINIMUM = 180
WOMENS_CRICKET = re.compile(r"\b(?:women|womens|female|wpl)\b")


def fail(message: str) -> None:
    raise ValueError(message)


def load_bank(path: Path) -> list[dict[str, Any]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"Cannot read {path.relative_to(ROOT)}: {exc}")
    if not isinstance(value, list):
        fail(f"{path.relative_to(ROOT)} must contain a JSON array")
    return value


def normalized(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return " ".join(re.findall(r"[a-z0-9]+", text))


def valid_link(url: object) -> bool:
    if not isinstance(url, str):
        return False
    parsed = urlsplit(url)
    return parsed.scheme == "https" and bool(parsed.netloc)


def validate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen_ids: set[str] = set()
    seen_prompts: dict[str, str] = {}
    result = []
    for index, row in enumerate(rows, 1):
        where = f"question {index}"
        if not isinstance(row, dict):
            fail(f"{where} must be an object")
        qid, category, prompt = row.get("id"), row.get("category"), row.get("prompt")
        if not isinstance(qid, str) or not qid.strip():
            fail(f"{where} needs a non-empty string id")
        if qid in seen_ids:
            fail(f"duplicate question id: {qid}")
        seen_ids.add(qid)
        if not isinstance(category, str) or not category.strip():
            fail(f"{qid}: category must be a non-empty string")
        family_name = row.get("family", category)
        if not isinstance(family_name, str) or not family_name.strip():
            fail(f"{qid}: family must be a non-empty string")
        if not isinstance(prompt, str) or len(prompt.strip()) < 12:
            fail(f"{qid}: prompt must be a meaningful string (at least 12 characters)")
        key = normalized(prompt)
        if key in seen_prompts:
            fail(f"duplicate prompts: {seen_prompts[key]} and {qid}")
        seen_prompts[key] = qid
        answers, source = row.get("answers"), row.get("source")
        if not isinstance(answers, list) or not answers:
            fail(f"{qid}: answers must be a non-empty array")
        answer_names: set[str] = set()
        top_answers = 0
        for answer in answers:
            if not isinstance(answer, dict) or not isinstance(answer.get("name"), str) or not answer["name"].strip():
                fail(f"{qid}: every answer needs a non-empty name")
            name = normalized(answer["name"])
            if name in answer_names:
                fail(f"{qid}: duplicate answer name {answer['name']!r}")
            answer_names.add(name)
            runs = answer.get("runs")
            if type(runs) is not int or runs not in (1, 2, 4, 6):
                fail(f"{qid}: answer {answer['name']!r} needs a run value of 1, 2, 4, or 6")
            if runs == 6:
                top_answers += 1
            if not isinstance(answer.get("evidence"), str) or not answer["evidence"].strip():
                fail(f"{qid}: answer {answer['name']!r} needs supporting evidence")
            if "url" in answer and not valid_link(answer["url"]):
                fail(f"{qid}: answer links must use HTTPS")
            aliases = answer.get("aliases", [])
            if not isinstance(aliases, list) or any(not isinstance(alias, str) or not alias.strip() for alias in aliases):
                fail(f"{qid}: aliases must be an array of non-empty strings")
        if not top_answers:
            fail(f"{qid}: every question needs a six-run answer")
        if not isinstance(source, dict) or not isinstance(source.get("label"), str) or not source["label"].strip() or not valid_link(source.get("url")):
            fail(f"{qid}: source needs a non-empty label and HTTPS URL")
        result.append(row)
    return result


def family(row: dict[str, Any]) -> str:
    return row.get("family", row["category"]).casefold()


def is_womens_cricket(row: dict[str, Any]) -> bool:
    labels = (row.get("gender", ""), row["id"], row["category"], row["prompt"], row["source"]["label"])
    return any(WOMENS_CRICKET.search(normalized(label)) for label in labels)


def schedule(rows: list[dict[str, Any]], start: dt.date) -> dict[str, Any]:
    """Spread the scarcer kinds of questions across the whole calendar."""
    def stable_key(row: dict[str, Any]) -> str:
        return hashlib.sha256((start.isoformat() + "\0" + row["id"]).encode()).hexdigest()

    day_count = len(rows) // QUESTIONS_PER_DAY
    days: list[list[dict[str, Any]]] = [[] for _ in range(day_count)]
    pools: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sorted(rows, key=stable_key):
        pools[family(row)].append(row)
    for _ in range(len(rows) % QUESTIONS_PER_DAY):
        pools[max(pools, key=lambda key: len(pools[key]))].pop()

    first_ball = next((row for row in rows if row["id"] == "mens-cwc-champions"), None)
    if first_ball:
        days[0].append(first_ball)
        pools[family(first_ball)].remove(first_ball)
    leaderboard_families = {"batting", "bowling"}
    for key in sorted(pools, key=lambda name: (name in leaderboard_families, len(pools[name]), name)):
        questions = pools[key]
        for index, row in enumerate(questions):
            target = (index + 0.5) * day_count / len(questions)
            candidates = [i for i, day in enumerate(days) if len(day) < QUESTIONS_PER_DAY]
            slot = min(candidates, key=lambda i: (
                sum(family(other) == key for other in days[i]),
                key not in leaderboard_families and any(
                    family(other) not in leaderboard_families for other in days[i]
                ),
                abs(i + 0.5 - target),
                sum(other["category"] == row["category"] for other in days[i]),
            ))
            days[slot].append(row)

    opening_families = {"franchise", "tournament history", "career milestones"}
    for index, day in enumerate(days):
        opener = first_ball if index == 0 and first_ball else max(
            day, key=lambda row: (family(row) in opening_families, len(row["answers"]))
        )
        day.remove(opener)
        ordered = [opener]
        while day:
            previous = ordered[-1]
            row = min(day, key=lambda item: (
                family(item) == family(previous),
                item["category"] == previous["category"],
                stable_key(item),
            ))
            day.remove(row)
            ordered.append(row)
        days[index] = ordered
    return {"startDate": start.isoformat(), "days": days}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="require at least 30 complete daily overs")
    parser.add_argument("--start-date", default=DEFAULT_START.isoformat(), help="first puzzle date (YYYY-MM-DD)")
    parser.add_argument("--output", type=Path, default=ROOT / "site" / "puzzles.json")
    args = parser.parse_args()
    try:
        start = dt.date.fromisoformat(args.start_date)
        inputs = [ROOT / "content" / "puzzles.json", ROOT / "content" / "generated.json"]
        rows = []
        for path in inputs:
            if path.exists():
                rows.extend(load_bank(path))
        rows = [row for row in validate(rows) if not is_womens_cricket(row)]
        if len(rows) < QUESTIONS_PER_DAY:
            if args.strict or rows:
                fail(f"Need at least {QUESTIONS_PER_DAY} distinct validated questions; found {len(rows)}")
            print("Development schedule: no puzzle bank found; writing an empty schedule.", file=sys.stderr)
            payload = {"startDate": start.isoformat(), "days": []}
        else:
            if args.strict and len(rows) < STRICT_MINIMUM:
                fail(f"Strict build needs at least {STRICT_MINIMUM} validated questions (30 complete days); found {len(rows)}")
            payload = schedule(rows, start)
            if len(rows) % QUESTIONS_PER_DAY:
                print(f"Using {len(payload['days'])} complete days; {len(rows) % QUESTIONS_PER_DAY} unused question(s) remain.", file=sys.stderr)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {len(payload['days'])} days from {len(rows)} validated questions to {args.output}")
        return 0
    except ValueError as exc:
        print(f"Schedule build failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
