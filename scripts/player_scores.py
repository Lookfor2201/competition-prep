"""Calculate player skill scores and evidence-backed rankings for competition roles."""

import argparse
import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path


def skill_scores(records):
    seen = {}
    grouped = defaultdict(list)
    for record in records:
        record_id = record["id"]
        if record_id in seen:
            if seen[record_id] != record:
                raise ValueError(f"Conflicting evidence ID: {record_id}")
            continue
        if not all(record[key] for key in ("id", "player", "skill", "coach", "evidence")):
            raise ValueError(f"Incomplete evidence: {record_id}")
        score = record["score"]
        if type(score) is not int or not 0 <= score <= 4:
            raise ValueError(f"Score outside 0–4: {record_id}")
        if record["stage"] not in ("baseline", "training"):
            raise ValueError(f"Invalid stage: {record_id}")
        if record["stage"] == "training" and not record.get("order"):
            raise ValueError(f"Training evidence needs a work order: {record_id}")
        date.fromisoformat(record["date"])
        seen[record_id] = record
        grouped[record["player"], record["skill"]].append(record)

    profiles = defaultdict(dict)
    for (player, skill), entries in grouped.items():
        # Input order breaks ties for assessments recorded on the same day.
        entries.sort(key=lambda entry: date.fromisoformat(entry["date"]))
        training = [entry for entry in entries if entry["stage"] == "training"]
        selected = training[-3:] if training else entries[-1:]
        profiles[player][skill] = {
            "score": sum(entry["score"] for entry in selected) / len(selected),
            "records": [entry["id"] for entry in selected],
            "work_orders": [entry["order"] for entry in training[-3:]],
        }
    return profiles


def rank_roles(profiles, roles):
    results = []
    for role in roles:
        weights = role["weights"]
        minimums = role.get("minimums", {})
        if not weights or any(type(value) not in (int, float) or not math.isfinite(value) or value <= 0
                              for value in weights.values()):
            raise ValueError(f"Invalid weights: {role['role']}")
        if any(skill not in weights or type(value) not in (int, float) or not 0 <= value <= 4
               for skill, value in minimums.items()):
            raise ValueError(f"Invalid minimum score: {role['role']}")
        ranked, pending = [], []
        for player in dict.fromkeys(role["eligible"]):
            skills = profiles.get(player, {})
            missing = [skill for skill in weights if skill not in skills]
            below = [skill for skill, minimum in minimums.items()
                     if skill in skills and skills[skill]["score"] < minimum]
            if missing or below:
                pending.append({"player": player, "missing": missing, "below_minimum": below})
                continue
            score = sum(skills[skill]["score"] * weight for skill, weight in weights.items())
            ranked.append({
                "player": player,
                "score": round(25 * score / sum(weights.values()), 2),
                "skills": {skill: skills[skill] for skill in weights},
            })
        ranked.sort(key=lambda entry: (-entry["score"], entry["player"]))
        results.append({"role": role["role"], "ranked": ranked, "pending": pending})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("roles", type=Path)
    args = parser.parse_args()
    try:
        records = json.loads(args.evidence.read_text(encoding="utf-8-sig"))
        roles = json.loads(args.roles.read_text(encoding="utf-8-sig"))
        profiles = skill_scores(records)
        report = {"profiles": profiles, "roles": rank_roles(profiles, roles)}
    except (KeyError, ValueError, TypeError, OSError) as error:
        parser.exit(2, f"{error}\n")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
