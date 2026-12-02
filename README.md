# MaratonaScore

[![Version](https://img.shields.io/badge/version-2.0.0-blue.svg)](https://github.com/MaratonaCIn/MaratonaScore)
[![Build Status](https://github.com/MaratonaCIn/MaratonaScore/workflows/Build%20and%20Test/badge.svg)](https://github.com/MaratonaCIn/MaratonaScore/actions)
[![License](https://img.shields.io/badge/license-Apache%202.0-green.svg)](LICENSE)
[![C++](https://img.shields.io/badge/C++-20-00599C.svg?logo=c%2B%2B)](https://isocpp.org/)
[![CMake](https://img.shields.io/badge/CMake-3.15+-064F8C.svg?logo=cmake)](https://cmake.org/)

> Performance-based scoring system for competitive programming marathons.

**MaratonaScore** automatically processes contest and homework scoreboards (Excel format exported from vJudge) and generates a unified ranking with weighted scores, ranking bonuses, and finals integration.

## 📌 About Version 2.0.0

This version represents a **complete redesign** with different architectural goals. Version 1.x was a JavaScript-based browser automation solution.

**Version 2.0.0** takes a different approach, built in C++20 with:

- Standalone architecture (shared library + executable)
- YAML-based configuration system
- Excel file processing from vJudge exports
- Cross-platform support (Windows, Linux, macOS)
- Enhanced configurability and extensibility

### Purpose and Use Case

**MaratonaScore** is actively used by **[MaratonaCIn](https://github.com/MaratonaCIn)** (the competitive programming team from CIn-UFPE) for their **team selection process**.

The system is designed for **extended marathon-style competitions** spanning multiple weeks, combining:

- **Regular contests** (typically held on vJudge)
- **Homework assignments** (extended practice problems)
- **Finals** (usually hosted on Codeforces for the top performers)

This format allows comprehensive evaluation of contestants over time, rewarding both contest performance and consistent problem-solving practice.

---

## 🚀 Quickstart

### 1. Build the project

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

### 2. Prepare your data

Create `data/` and place the numbered vJudge exports there:

```bash
mkdir -p data
```

For the selection, use `1.xlsx` through `10.xlsx` and keep homework
exports (`H*.xlsx`) out of that folder. The finals import creates
`data/finals.txt` when the Codeforces results are available. The clone
already includes `settings/config.yaml` and `settings/blacklist.txt`.

**Important**: Excel files must be exported from **vJudge** with:

- ✅ **Timestamps enabled** (to distinguish in-time vs upsolving submissions)
- ✅ **Upsolving active** (to track post-deadline problem solves)

### 3. Configure the system

The current selection uses four-hour contests for rounds 1–6 and five-hour
contests for rounds 7–10. Configure those limits in
[`settings/config.yaml`](settings/config.yaml):

```yaml
time_limits:
  contest: 300      # Default in minutes
  homework: 9600
  contest_overrides:
    1.xlsx: 240
    2.xlsx: 240
    3.xlsx: 240
    4.xlsx: 240
    5.xlsx: 240
    6.xlsx: 240
    7.xlsx: 300
    8.xlsx: 300
    9.xlsx: 300
    10.xlsx: 300

base_values:
  contest: 4        # Base points per problem in contest
  homework: 0
  upsolving: 0

score_bonuses:
  contest: 20       # Ranking bonus for 1st place in contests
  homework: 10      # Ranking bonus for 1st place in homeworks

person_bonuses:
  contest: 5        # Number of top solvers who receive linearly decreasing bonus
  homework: 5       # 1st place gets full bonus, 2nd-Nth get progressively less

contest_settings:
  number_of_contests: 10
  ignore_worst_contests: 2  # Drop the 2 worst contests
```

### 4. Run with sample data (recommended for first-time users)

Test the installation with the included sample data:

```bash
cd build/bin
./maratona_score ../../sample/data/ ../../sample/settings/
```

This will process the sample contests and generate `scoreboard.csv` in `build/bin/`.

> **💡 Pro tip**: The `sample/` directory contains real example data that's perfect for:
>
> - Testing your installation
> - Understanding the expected file formats
> - Learning how the scoring system works
> - Debugging configuration changes

### 5. Run with your own data

From the project root, generate the ranking by running:

```bash
./build/bin/maratona_score ./data ./settings ./scoreboard.csv
```

`scoreboard.csv` is written to the project root.

---

## 💻 Usage

### Command-Line Arguments

```bash
maratona_score [data_path] [settings_path] [output_path]
```

**Arguments** (all optional):

1. **`data_path`**: Directory containing Excel files (default: `./data/`)
2. **`settings_path`**: Directory with config.yaml and blacklist.txt (default: `./settings/`)
3. **`output_path`**: Path for the output CSV file (default: `./scoreboard.csv`)

**Examples:**

```bash
# Use defaults (./data/, ./settings/, ./scoreboard.csv)
./maratona_score

# Custom data and settings directories
./maratona_score ./my_data/ ./my_settings/

# Custom everything including output file
./maratona_score ./2024_data/ ./2024_settings/ ./results/final_scores.csv

# Use sample data for testing
./maratona_score ../../sample/data/ ../../sample/settings/ ./test_output.csv
```

**Note**: Paths ending with `/` are treated as directories. If `output_path` is a directory, the file will be named `scoreboard.csv` within that directory.

---

The CSV shows points per regular contest and for the final, including placement
bonuses. Each stage column shows the points earned before the drops.
`Discarded Contests` lists recorded results removed from the totals. Absences
appear as zero and can fill a drop slot. The CSV omits homework and upsolving
columns. `Total Contest Score` contains the retained points for solved problems,
`Bonus Score` contains the retained placement bonuses, and `Overall Score`
contains the ranking total.

## 📊 How It Works

The system calculates scores based on three factors:

### 1. **Problems Solved**

Each solved problem earns points depending on activity type and submission time:

- A regular contest awards `base_values.contest × 1.10^(contest_number - 1)`
  per problem solved within its time limit. With a base value of 4, a problem
  is worth 4 points in contest 1 and about 9.43 in contest 10.
- Each problem solved in the final is worth 20 points.
- Upsolving and homework contribute zero with the selection inputs and
  configuration above. Homework files, if supplied, can still award placement
  bonuses.

### 2. **Ranking Bonuses**

Top N solvers receive linearly decreasing bonuses based on their placement:

Regular contests and the final award 20, 16, 12, 8, and 4 points for first
through fifth place. Placement is determined by problems solved and then
by lower penalty.

The number of ranked positions (`person_bonuses`) and max bonus values (`score_bonuses`) are configurable.

### 3. **Worst Results Dropped**

The two lowest regular contest scores are dropped per team with
`ignore_worst_contests: 2`. The drop compares the sum of solved-problem points
and the placement bonus for each contest. The final is added after the drops.

### Calculation Example

**Scenario**: A team solves 3 problems within the deadline in contest 1 and finishes in 2nd place.

```text
Points from problems = 3 × 4 = 12 points
Ranking bonus (top 2) = 16 points  (1st: 20, 2nd: 16, 3rd: 12, 4th: 8, 5th: 4)
─────────────────────────────────────
Total = 28 points
```

---

## 📁 Expected Data Structure

```text
data/
├── 1.xlsx           # Contest 1
├── 2.xlsx           # Contest 2
├── H1.xlsx          # Homework 1
├── H2.xlsx          # Homework 2
├── ...
└── finals.txt       # Finals results (optional)

settings/
├── config.yaml      # System configuration
└── blacklist.txt    # Team IDs to exclude (one per line)
```

### Excel File Format (vJudge Export)

Excel files (`.xlsx`) **must be exported from vJudge** with the following settings:

- **✅ Enable timestamps**: Required to differentiate in-time submissions from upsolving
- **✅ Enable upsolving**: Required to track post-deadline problem solves

The exported scoreboards should follow ICPC-style format with:

- Team information columns (name, ID)
- Problem columns with submissions/acceptances
- Timestamp information

### Finals

For an individual ICPC-style Codeforces contest, save the finished, unfrozen
`contest.standings` API response as JSON. From the project root, run:

```bash
python3 scripts/import_codeforces_finals.py standings.json &&
  ./build/bin/maratona_score ./data ./settings ./scoreboard.csv
```

For a Codeforces Gym contest, create an API key using an account with access
to the contest. Set the credentials in a local `.env` file at the project root:

```dotenv
CODEFORCES_API_KEY=
CODEFORCES_API_SECRET=
```

Fill in both values. The file is ignored by Git, and values already set in
your terminal take precedence. Then pass the numeric Gym ID:

```bash
python3 scripts/import_codeforces_finals.py --contest-id 123456 &&
  ./build/bin/maratona_score ./data ./settings ./scoreboard.csv
```

To save the response for a rehearsal or later import, run
`python3 scripts/import_codeforces_finals.py --contest-id 123456 --download-json standings.json`.

### Match Codeforces participants to the vJudge ranking

Create `handles.csv` in the project root using the exact `Team ID` values
from `scoreboard.csv`. For example:

```csv
codeforces_handle,vjudge_team_id
SSerbS,Samuel Serbim
,m_ceci
```

Use a mapping for the same edition as the contest exports. The importer
processes only official `CONTESTANT` entries, so virtual, practice, and
out-of-competition entries are skipped. It matches the remaining handles
against `handles.csv` and writes `data/finals.txt`. If an official handle has no saved mapping, the importer
fills a blank CSV row when the Codeforces handle or team name matches exactly
one VJudge ID, ignoring case. Existing mappings take priority. Exact matches
are saved even when other handles still need review. The importer keeps the
previous finals file when any handle remains unresolved. For rehearsals or
contests with guests, use `--skip-unmapped` to report and exclude those
participants. Placement bonuses are calculated among the imported participants.
Use `--handles` to choose a different mapping or `--output` to choose a
different finals file. Keep `.env`, `handles.csv`, and the selection data local.

### Rehearse with the previous selection

Use the previous edition's vJudge exports and mapping. For that edition, use
a 300-minute contest limit and omit the per-file overrides. From the project
root, run:

```bash
python3 scripts/import_codeforces_finals.py --contest-id 106443 --skip-unmapped &&
  ./build/bin/maratona_score ./data ./settings ./scoreboard.csv
```

The importer prints the excluded handles. Before using a result as official,
check that the excluded handles are outside the selection. For the current
selection, use its own Gym ID and run with all eligible handles mapped.

### Manual finals entry

You can also enter results manually in [`data/finals.txt`](templates/data/finals.txt).

**Format**: Plain text file with one team per line in the format:

```text
TeamID ProblemsSolved Penalty
```

**Example**:

```text
alice_team 5 245
bob_squad 4 180
charlie_code 3 120
```

**Fields**:

- `TeamID`: Exact team identifier from the ranking. Spaces are allowed.
- `ProblemsSolved`: Number of problems solved during finals
- `Penalty`: Total penalty time (ICPC format)

**Notes**:

- Finals are optional - the system works without them
- This format allows integration of external platforms (Codeforces, AtCoder, etc.)
- The finals contest is added as a special contest after all regular contests
- Each solved problem in the finals is worth 20 points. Placement bonuses follow the regular contest rules.

### Blacklist

To exclude teams from ranking, add their IDs to [`settings/blacklist.txt`](templates/settings/blacklist.txt):

```text
# Lines starting with # are comments
TeamID123
TeamID456
```

---

## 🏗️ Building

### Requirements

- **C++20 compiler**: GCC 10+, Clang 10+, or MSVC 2019+
- **CMake**: 3.15 or higher
- **Internet connection**: For automatic dependency fetching

### Dependencies (managed automatically)

- [OpenXLSX](https://github.com/troldal/OpenXLSX) - Excel file reading
- [yaml-cpp](https://github.com/jbeder/yaml-cpp) - YAML configuration parsing

### Release Build

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

### Debug Build

Debug builds append a `d` suffix to binaries:

```bash
cmake -B build -DCMAKE_BUILD_TYPE=Debug
cmake --build build
# Generates: maratona_scored.exe and MaratonaScoreLibd.dll
```

### Generated Files

```text
build/
├── bin/
│   ├── maratona_score(.exe)      # Main executable
│   └── MaratonaScoreLib.dll/.so  # Shared library
└── lib/
    └── MaratonaScoreLib.lib/.a   # Import library (Windows)
```

To distribute, copy both files from the `build/bin/` folder.

---

## 🗂️ Project Structure

```text
MaratonaScore/
├── src/
│   ├── include/              # Public headers
│   │   ├── models/           # Contest, Contestant, Performance, Scoreboard
│   │   ├── parser/           # ScoreboardParser, FinalParser
│   │   ├── score/            # Scoring calculation logic
│   │   ├── utils/            # Blacklist, Settings, StringUtils
│   │   └── export.hpp        # DLL export macros
│   ├── src/                  # Implementations (.cpp)
│   └── main.cpp              # Executable entry point
├── sample/                   # Sample data for testing
│   ├── data/                 # Example contest Excel files
│   └── settings/             # Example configuration files
├── templates/                # Configuration templates (for your own data)
├── CMakeLists.txt            # Root build configuration
└── README.md
```

### Architecture

The project uses a **library + executable** architecture:

- **MaratonaScoreLib** (DLL/shared library): Contains all business logic
- **maratona_score** (executable): Thin wrapper that calls the library

This allows reusing the library in other projects (GUI, tests, etc.).

---

## 🐛 Troubleshooting

### "MaratonaScoreLib.dll not found"

**Solution**: Run the program from inside `build/bin/` or copy the DLL to the same directory as the executable.

```bash
cd build/bin
./maratona_score ../../data/ ../../settings/
```

### Errors reading Excel files

**Common causes**:

- File doesn't exist or incorrect path
- Excel format incompatible (must be vJudge export with timestamps and upsolving)
- Corrupted file
- Missing timestamp columns (export without timestamps enabled)

**Solution**: Verify the path and ensure files are exported from vJudge with the correct settings.

### Build issues

**Solution**: Clean the build and try again:

```bash
rm -rf build
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build
```

---

## 🤝 Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for details on:

- Setting up the development environment
- Code standards
- Submitting pull requests
- Internal project architecture

---

## 📄 License

This project is licensed under the [Apache License 2.0](LICENSE).

```text
Copyright 2025 MaratonaCIn

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0
```

---

## 📧 Contact

To report bugs, suggest features, or ask questions, open an [issue](https://github.com/MaratonaCIn/MaratonaScore/issues) in the repository.

---

**Built with ❤️ by the [MaratonaCIn](https://github.com/MaratonaCIn) team**
