#!/usr/bin/env python3
"""Convert a Codeforces ICPC standings response into MaratonaScore finals."""

import argparse
import csv
import hashlib
import io
import json
import os
import secrets
import sys
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


def gym_credentials(env_path):
    names = ("CODEFORCES_API_KEY", "CODEFORCES_API_SECRET")
    values = {}
    try:
        with env_path.open(encoding="utf-8-sig") as source:
            for line in source:
                name, separator, value = line.partition("=")
                name = name.strip()
                if not separator or name not in names:
                    continue
                value = value.strip()
                if len(value) >= 2 and value[0] in ("'", '"') and value[-1] == value[0]:
                    value = value[1:-1]
                values[name] = value
    except FileNotFoundError:
        pass

    key, secret = (os.environ.get(name) or values.get(name) for name in names)
    if not key or not secret:
        raise ValueError("set CODEFORCES_API_KEY and CODEFORCES_API_SECRET in .env or the terminal")
    return key, secret


def fetch_gym_standings(contest_id):
    key, secret = gym_credentials(Path(__file__).resolve().parent.parent / ".env")

    method = "contest.standings"
    params = sorted([
        ("apiKey", key),
        ("contestId", str(contest_id)),
        ("time", str(int(time.time()))),
    ])
    prefix = secrets.token_hex(3)
    signing_query = "&".join(f"{name}={value}" for name, value in params)
    signed_text = f"{prefix}/{method}?{signing_query}#{secret}"
    signature = prefix + hashlib.sha512(signed_text.encode("utf-8")).hexdigest()
    query = urlencode(params + [("apiSig", signature)])
    try:
        with urlopen(f"https://codeforces.com/api/{method}?{query}", timeout=30) as response:
            return json.load(response)
    except HTTPError as error:
        try:
            failure = json.load(error)
        except (ValueError, OSError):
            raise ValueError(f"Codeforces returned HTTP {error.code}") from None
        if isinstance(failure, dict) and failure.get("status") == "FAILED":
            return failure
        raise ValueError(f"Codeforces returned HTTP {error.code}") from None
    except URLError:
        raise ValueError("could not connect to Codeforces") from None


MAPPING_FIELDS = ["codeforces_handle", "vjudge_team_id"]


def load_mapping(path):
    mapping = {}
    teams = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != MAPPING_FIELDS:
            raise ValueError("expected codeforces_handle,vjudge_team_id in the CSV")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"invalid CSV row {reader.line_num}")
            handle = row["codeforces_handle"].strip().casefold()
            team_id = row["vjudge_team_id"]
            if not team_id or team_id != team_id.strip() or team_id.startswith("#") or any(
                character in team_id for character in "\r\n"
            ):
                raise ValueError(f"invalid VJudge ID on CSV row {reader.line_num}")
            if handle in mapping or team_id in teams:
                raise ValueError(f"duplicate mapping on CSV row {reader.line_num}")
            if handle:
                mapping[handle] = team_id
            teams[team_id] = row
    return mapping, teams


def nonnegative_integer(value, label):
    if type(value) not in (int, float) or not 0 <= value <= 2_147_483_647 or int(value) != value:
        raise ValueError(f"{label} must be a nonnegative integer")
    return int(value)


def convert(response, mapping, teams):
    if response["status"] != "OK":
        raise ValueError(f"Codeforces API error: {response.get('comment', 'unknown error')}")
    standings = response["result"]
    contest = standings["contest"]
    if contest["type"] != "ICPC":
        raise ValueError("the finals importer requires ICPC scoring")
    if contest["phase"] != "FINISHED" or contest["frozen"] is not False:
        raise ValueError("the contest must be finished and the standings unfrozen")

    team_ids_by_name = {}
    for team_id in teams:
        team_ids_by_name.setdefault(team_id.casefold(), []).append(team_id)

    missing = set()
    discovered = {}
    seen = set()
    seen_handles = set()
    results = []
    for row in standings["rows"]:
        party = row["party"]
        if party["participantType"] != "CONTESTANT":
            continue
        if len(party["members"]) != 1:
            raise ValueError("the finals importer requires one Codeforces handle per entry")
        handle = party["members"][0]["handle"]
        handle_key = handle.casefold()
        if handle_key in seen_handles:
            raise ValueError(f"duplicate official result for {handle}")
        seen_handles.add(handle_key)
        team_id = mapping.get(handle_key)
        if team_id is None:
            names = [handle, party.get("teamName") or ""]
            candidates = {
                candidate for name in names
                for candidate in team_ids_by_name.get(name.casefold(), ())
            }
            if len(candidates) != 1:
                missing.add(handle)
                continue
            team_id = candidates.pop()
            if teams[team_id]["codeforces_handle"].strip():
                missing.add(handle)
                continue
            discovered[team_id] = handle
        if team_id in seen:
            raise ValueError(f"duplicate official result for {team_id}")
        seen.add(team_id)
        solved = nonnegative_integer(row["points"], f"points for {handle}")
        if solved > len(standings["problems"]):
            raise ValueError(f"solved count exceeds the number of problems for {handle}")
        penalty = nonnegative_integer(row["penalty"], f"penalty for {handle}")
        rank = nonnegative_integer(row["rank"], f"rank for {handle}")
        results.append((rank, team_id, solved, penalty))
    results.sort(key=lambda result: result[0])
    return results, discovered, missing


def replace_text(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
        ) as output:
            temporary = Path(output.name)
            output.write(contents)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("standings", nargs="?", type=Path, help="saved standings JSON")
    source.add_argument("--contest-id", type=int, help="Codeforces Gym contest ID")
    parser.add_argument("--download-json", type=Path, metavar="PATH",
                        help="save Gym standings JSON without importing results")
    parser.add_argument("--skip-unmapped", action="store_true",
                        help="exclude official participants without a mapping")
    parser.add_argument("--handles", type=Path, default=Path("handles.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/finals.txt"))
    args = parser.parse_args()
    if args.contest_id is not None and args.contest_id <= 0:
        parser.error("--contest-id must be positive")
    if args.download_json is not None and args.contest_id is None:
        parser.error("--download-json requires --contest-id")

    try:
        if args.standings is None:
            response = fetch_gym_standings(args.contest_id)
        else:
            if args.standings.resolve() in {args.output.resolve(), args.handles.resolve()}:
                raise ValueError("standings must differ from the mapping and finals files")
            with args.standings.open(encoding="utf-8-sig") as source_file:
                response = json.load(source_file)

        if args.download_json is not None:
            if args.download_json.resolve() in {args.handles.resolve(), args.output.resolve()}:
                raise ValueError("JSON path must differ from the mapping and finals files")
            if response["status"] != "OK":
                raise ValueError(f"Codeforces API error: {response.get('comment', 'unknown error')}")
            replace_text(args.download_json, json.dumps(response, ensure_ascii=False) + "\n")
            print(f"Saved Codeforces standings to {args.download_json}")
            return

        if args.output.resolve() == args.handles.resolve():
            raise ValueError("output must differ from the mapping file")
        mapping, teams = load_mapping(args.handles)
        results, discovered, missing = convert(response, mapping, teams)
        if discovered:
            for team_id, handle in discovered.items():
                teams[team_id]["codeforces_handle"] = handle
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=MAPPING_FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(teams.values())
            replace_text(args.handles, buffer.getvalue())
            print(f"Saved {len(discovered)} exact matches to {args.handles}")
        if missing:
            message = f"unmapped Codeforces handles: {', '.join(sorted(missing))}"
            if not args.skip_unmapped:
                raise ValueError(message)
            print(f"Skipped {len(missing)} {message}", file=sys.stderr)
        if not results:
            raise ValueError("no official results to import")
        finals = "".join(f"{team_id} {solved} {penalty}\n"
                         for _, team_id, solved, penalty in results)
        replace_text(args.output, finals)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error) as error:
        parser.exit(1, f"Import failed: {error}\n")
    print(f"Imported {len(results)} official results into {args.output}")


if __name__ == "__main__":
    main()
