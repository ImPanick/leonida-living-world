"""Read synthetic scenarios; print deterministic reports or unfilled field cards."""

import argparse
import json
from pathlib import Path
import sys
import sqlite3

from .config import Config
from .field import CASES, field_card
from .scenario import Scenario, compare, run
from .world_scenario import WorldScenario, run_world


def write_report(report, destination):
    text = json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if destination:
        if destination.suffix != ".json":
            raise ValueError("report output must have a .json suffix")
        # Exclusive creation: never replace an input, existing report or save.
        with destination.open("x", encoding="utf-8") as stream:
            stream.write(text)
    else:
        sys.stdout.write(text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("run", "compare"):
        sub = commands.add_parser(command)
        sub.add_argument("scenario", type=Path)
        sub.add_argument("--config", type=Path)
        sub.add_argument("--output", type=Path)
        if command == "compare":
            sub.add_argument("--check", action="store_true", help="verify explicit synthetic summary expectations")
    card = commands.add_parser("field-card")
    card.add_argument("--case", choices=sorted(CASES), required=True)
    card.add_argument("--output", type=Path)
    ambient = commands.add_parser("world", help="run an abstract standalone ambient-world scenario")
    ambient.add_argument("scenario", type=Path)
    ambient.add_argument("--config", type=Path)
    ambient.add_argument("--output", type=Path)
    ambient.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "field-card":
            report = field_card(args.case)
        elif args.command == "world":
            config = Config.load(args.config) if args.config else Config()
            report = run_world(WorldScenario.load(args.scenario, config), config, args.check)
        else:
            config = Config.load(args.config) if args.config else Config()
            scenario = Scenario.load(args.scenario, config)
            report = compare(scenario, config, args.check) if args.command == "compare" else run(scenario, config)
        write_report(report, args.output)
        return 1 if report.get("expectation_failures") else 0
    except (ValueError, OSError, UnicodeError, RecursionError, sqlite3.Error) as error:
        print(f"living-world: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
