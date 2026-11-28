"""Interactive command-line interface for the Family Gift Exchange.

Great for practicing Python or running a quick draw straight from your terminal.
Usage:
    python3 cli.py
    python3 cli.py --sample
    python3 cli.py --load family.json
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
from typing import Dict, List, Optional

from matcher import (
    MAX_PARTICIPANTS,
    ExchangeError,
    Person,
    generate_exchange,
    normalize_name,
    sample_family,
)


def prompt_family() -> List[Person]:
    """Collect family members and relationships interactively."""
    print(f"\nEnter family member names (2 to {MAX_PARTICIPANTS} people).")
    print("Press Enter on a blank line when you are done.\n")

    names: List[str] = []
    seen = set()
    while len(names) < MAX_PARTICIPANTS:
        raw = input(f"  Member {len(names) + 1}: ").strip()
        if not raw:
            if len(names) < 2:
                print("  Please enter at least 2 family members.")
                continue
            break
        clean = normalize_name(raw)
        if clean.lower() in seen:
            print(f"  '{clean}' is already in the list.")
            continue
        seen.add(clean.lower())
        names.append(clean)

    people_map: Dict[str, Person] = {name: Person(name=name) for name in names}
    lookup = {name.lower(): name for name in names}

    print("\nNow set relationships (press Enter to skip any question).")
    print(f"Family members: {', '.join(names)}\n")

    for name in names:
        person = people_map[name]

        if not person.spouse:
            spouse_input = input(f"  {name}'s spouse: ").strip()
            if spouse_input:
                match = lookup.get(spouse_input.lower())
                if match and match != name:
                    person.spouse = match
                    people_map[match].spouse = name
                else:
                    print(f"    (Skipped: '{spouse_input}' is not another family member.)")

        children_input = input(
            f"  {name}'s children (comma-separated, if any): "
        ).strip()
        if children_input:
            for item in children_input.split(","):
                child = lookup.get(item.strip().lower())
                if child and child != name and child not in person.children:
                    person.children.append(child)

        last_year_input = input(
            f"  Who did {name} give to last year (blank if unknown): "
        ).strip()
        if last_year_input:
            match = lookup.get(last_year_input.lower())
            if match and match != name:
                person.last_year_recipient = match

    return list(people_map.values())


def load_family(path: Path) -> List[Person]:
    data = json.loads(path.read_text(encoding="utf-8"))
    raw_people = data.get("people", data) if isinstance(data, dict) else data
    return [
        Person(
            name=p["name"],
            spouse=p.get("spouse"),
            children=list(p.get("children") or []),
            last_year_recipient=p.get("last_year_recipient"),
        )
        for p in raw_people
    ]


def save_exchange(path: Path, people: List[Person], draw: Dict[str, str]) -> None:
    payload = {
        "people": [asdict(p) for p in people],
        "last_draw": draw,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved family & draw to {path}")


def print_draw(draw: Dict[str, str]) -> None:
    print("\n=== Family Gift Exchange Results ===")
    width = max(len(name) for name in draw)
    for idx, (giver, recipient) in enumerate(draw.items(), start=1):
        print(f"  {idx:2d}. {giver:<{width}}  -->  {recipient}")
    print("====================================\n")


def run_interactive_draw(people: List[Person]) -> None:
    previous_draw: Optional[Dict[str, str]] = None
    people_by_name = {p.name: p for p in people}

    while True:
        try:
            draw = generate_exchange(people, previous_draw=previous_draw)
        except ExchangeError as exc:
            print(f"\nError: {exc}")
            return

        print_draw(draw)
        previous_draw = draw

        print("Options:")
        print("  [r] Rerun analysis for a fresh draw")
        print("  [f] Flag a pair as 'happened last year' and rerun")
        print("  [s] Save family & draw to JSON (for next year)")
        print("  [q] Quit")

        choice = input("\nChoose an option (r/f/s/q): ").strip().lower()
        if choice == "r":
            continue
        if choice == "f":
            giver_list = list(draw.keys())
            num_raw = input(
                f"Enter the row number (1-{len(giver_list)}) that happened last year: "
            ).strip()
            if num_raw.isdigit() and 1 <= int(num_raw) <= len(giver_list):
                giver = giver_list[int(num_raw) - 1]
                recipient = draw[giver]
                people_by_name[giver].last_year_recipient = recipient
                print(
                    f"Recorded: {giver} gave to {recipient} last year. Rerunning..."
                )
            else:
                print("Invalid row number.")
        elif choice == "s":
            filename = input("Save file path [family_exchange.json]: ").strip()
            target = Path(filename or "family_exchange.json")
            save_exchange(target, people, draw)
        elif choice == "q":
            break
        else:
            print("Please enter r, f, s, or q.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Family Gift Exchange CLI")
    parser.add_argument(
        "--sample",
        action="store_true",
        help="Use the built-in 8-person sample family",
    )
    parser.add_argument(
        "--load",
        type=Path,
        help="Load a previously saved family JSON file",
    )
    args = parser.parse_args()

    if args.load:
        people = load_family(args.load)
    elif args.sample:
        people = sample_family()
    else:
        people = prompt_family()

    run_interactive_draw(people)


if __name__ == "__main__":
    main()
