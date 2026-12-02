#!/usr/bin/env python3
"""Convert a Codeforces ICPC standings response into MaratonaScore finals."""

import argparse
import csv
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


def load_mapping(path):
    mapping = {}
    team_ids = set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != ["codeforces_handle", "vjudge_team_id"]:
            raise ValueError("expected codeforces_handle,vjudge_team_id in the CSV")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"invalid CSV row {reader.line_num}")
            handle = row["codeforces_handle"].strip().casefold()
            if not handle:
                continue
            team_id = row["vjudge_team_id"]
            if not team_id or team_id != team_id.strip() or team_id.startswith("#") or any(
                character in team_id for character in "\r\n"
            ):
                raise ValueError(f"invalid VJudge ID on CSV row {reader.line_num}")
            if handle in mapping or team_id in team_ids:
                raise ValueError(f"duplicate mapping on CSV row {reader.line_num}")
            mapping[handle] = team_id
            team_ids.add(team_id)
    return mapping


def nonnegative_integer(value, label):
    if type(value) not in (int, float) or not 0 <= value <= 2_147_483_647 or int(value) != value:
        raise ValueError(f"{label} must be a nonnegative integer")
    return int(value)


def convert(response, mapping):
    if response["status"] != "OK":
        raise ValueError(f"Codeforces API error: {response.get('comment', 'unknown error')}")
    standings = response["result"]
    contest = standings["contest"]
    if contest["type"] != "ICPC":
        raise ValueError("the finals importer requires ICPC scoring")
    if contest["phase"] != "FINISHED" or contest["frozen"] is not False:
        raise ValueError("the contest must be finished and the standings unfrozen")

    missing = set()
    seen = set()
    results = []
    for row in standings["rows"]:
        party = row["party"]
        if party["participantType"] != "CONTESTANT":
            continue
        if len(party["members"]) != 1:
            raise ValueError("the finals importer requires one Codeforces handle per entry")
        handle = party["members"][0]["handle"]
        team_id = mapping.get(handle.casefold())
        if team_id is None:
            missing.add(handle)
            continue
        if team_id in seen:
            raise ValueError(f"duplicate official result for {team_id}")
        seen.add(team_id)
        solved = nonnegative_integer(row["points"], f"points for {handle}")
        if solved > len(standings["problems"]):
            raise ValueError(f"solved count exceeds the number of problems for {handle}")
        penalty = nonnegative_integer(row["penalty"], f"penalty for {handle}")
        rank = nonnegative_integer(row["rank"], f"rank for {handle}")
        results.append((rank, team_id, solved, penalty))
    if missing:
        raise ValueError(f"unmapped Codeforces handles: {', '.join(sorted(missing))}")
    if not results:
        raise ValueError("no official results to import")
    results.sort(key=lambda result: result[0])
    return results


def write_finals(path, results):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            for _, team_id, solved, penalty in results:
                output.write(f"{team_id} {solved} {penalty}\n")
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("standings", type=Path, help="JSON from Codeforces contest.standings")
    parser.add_argument("--handles", type=Path, default=Path("handles.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/finals.txt"))
    args = parser.parse_args()
    try:
        if args.output.resolve() in {args.standings.resolve(), args.handles.resolve()}:
            raise ValueError("output must differ from the input files")
        with args.standings.open(encoding="utf-8-sig") as source:
            response = json.load(source)
        results = convert(response, load_mapping(args.handles))
        write_finals(args.output, results)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print(f"Imported {len(results)} official results into {args.output}")


if __name__ == "__main__":
    main()
