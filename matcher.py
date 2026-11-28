"""Core matching engine for the Family Gift Exchange.

Rules enforced:
1. Family size must be between 2 and 20 people.
2. Nobody can give a gift to themselves.
3. Spouses cannot give gifts to each other (bidirectional).
4. Parents and children cannot give gifts to each other (bidirectional).
5. Nobody can give a gift to the person they gave to last year (directional).

The solver uses randomized backtracking with Minimum Remaining Values (MRV),
so it finds a valid assignment quickly (even for 20 people with many exclusions)
and produces varied results when you rerun the analysis.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Dict, List, Optional, Set, Tuple

MAX_PARTICIPANTS = 20
MIN_PARTICIPANTS = 2


@dataclass
class Person:
    """Represents one family member and their gift-exchange relationships."""

    name: str
    spouse: Optional[str] = None
    children: List[str] = field(default_factory=list)
    last_year_recipient: Optional[str] = None


class ExchangeError(ValueError):
    """Raised when the family setup is invalid or has no valid assignment."""


def normalize_name(name: str) -> str:
    """Strip extra whitespace from a participant's name."""
    return " ".join(name.strip().split())


def build_exclusions(people: List[Person]) -> Tuple[List[str], Dict[str, Set[str]]]:
    """Validate participants and build a map of forbidden recipients per giver.

    Returns:
        (ordered_names, exclusions_by_giver)
    """
    if len(people) < MIN_PARTICIPANTS:
        raise ExchangeError(
            f"Please add at least {MIN_PARTICIPANTS} family members to run an exchange."
        )
    if len(people) > MAX_PARTICIPANTS:
        raise ExchangeError(
            f"This exchange supports up to {MAX_PARTICIPANTS} family members "
            f"(you entered {len(people)})."
        )

    names: List[str] = []
    seen_lower: Set[str] = set()
    canonical_by_lower: Dict[str, str] = {}

    for person in people:
        clean = normalize_name(person.name)
        if not clean:
            raise ExchangeError("Every family member must have a non-empty name.")
        lower = clean.lower()
        if lower in seen_lower:
            raise ExchangeError(f"Duplicate family member name: '{clean}'.")
        seen_lower.add(lower)
        canonical_by_lower[lower] = clean
        names.append(clean)

    def resolve(ref: Optional[str], context: str) -> Optional[str]:
        if ref is None:
            return None
        clean_ref = normalize_name(ref)
        if not clean_ref:
            return None
        key = clean_ref.lower()
        if key not in canonical_by_lower:
            raise ExchangeError(
                f"Unknown person '{clean_ref}' referenced in {context}."
            )
        return canonical_by_lower[key]

    # Everyone starts excluded from giving to themselves.
    exclusions: Dict[str, Set[str]] = {name: {name} for name in names}

    for person in people:
        giver = canonical_by_lower[normalize_name(person.name).lower()]

        # Rule: Spouses cannot give to each other (bidirectional).
        spouse = resolve(person.spouse, f"{giver}'s spouse")
        if spouse:
            if spouse == giver:
                raise ExchangeError(f"'{giver}' cannot be listed as their own spouse.")
            exclusions[giver].add(spouse)
            exclusions[spouse].add(giver)

        # Rule: Parents and children cannot give to each other (bidirectional).
        for child_raw in person.children:
            child = resolve(child_raw, f"{giver}'s children")
            if not child:
                continue
            if child == giver:
                raise ExchangeError(f"'{giver}' cannot be listed as their own child.")
            exclusions[giver].add(child)
            exclusions[child].add(giver)

        # Rule: Cannot give to the same person as last year (directional).
        last_year = resolve(
            person.last_year_recipient, f"{giver}'s last year recipient"
        )
        if last_year:
            if last_year == giver:
                raise ExchangeError(
                    f"'{giver}' cannot have given to themselves last year."
                )
            exclusions[giver].add(last_year)

    return names, exclusions


def _solve_assignment(
    names: List[str],
    allowed: Dict[str, List[str]],
    rng: random.Random,
    avoid_exact: Optional[Dict[str, str]] = None,
) -> Optional[Dict[str, str]]:
    """Find a valid one-to-one gift assignment using MRV backtracking."""
    assignment: Dict[str, str] = {}
    used_receivers: Set[str] = set()
    unassigned: Set[str] = set(names)

    def backtrack() -> bool:
        if not unassigned:
            if avoid_exact and assignment == avoid_exact:
                return False
            return True

        # MRV heuristic: choose the unassigned giver with the fewest remaining options.
        # Break ties randomly so reruns explore different solutions.
        best_giver: Optional[str] = None
        best_candidates: List[str] = []
        best_count = len(names) + 1

        givers = list(unassigned)
        rng.shuffle(givers)

        for giver in givers:
            candidates = [r for r in allowed[giver] if r not in used_receivers]
            count = len(candidates)
            if count == 0:
                return False
            if count < best_count:
                best_count = count
                best_giver = giver
                best_candidates = candidates
                if count == 1:
                    break

        assert best_giver is not None
        rng.shuffle(best_candidates)

        unassigned.remove(best_giver)
        for receiver in best_candidates:
            assignment[best_giver] = receiver
            used_receivers.add(receiver)

            if backtrack():
                return True

            used_receivers.remove(receiver)
            del assignment[best_giver]

        unassigned.add(best_giver)
        return False

    if backtrack():
        return assignment
    return None


def _diagnose_impossibility(
    names: List[str], allowed: Dict[str, List[str]]
) -> str:
    """Return a clear, helpful explanation when no valid draw is possible."""
    for name in names:
        if not allowed[name]:
            return (
                f"No valid draw is possible: '{name}' has no eligible recipients "
                "left after applying spouse, parent/child, and last-year rules."
            )

    receivable_by: Dict[str, List[str]] = {name: [] for name in names}
    for giver, recipients in allowed.items():
        for recipient in recipients:
            receivable_by[recipient].append(giver)

    for name in names:
        if not receivable_by[name]:
            return (
                f"No valid draw is possible: nobody is eligible to give a gift to "
                f"'{name}' under the current rules."
            )

    return (
        "No valid draw is possible with the current exclusions. "
        "Try removing one of last year's restrictions or adding more family members."
    )


def generate_exchange(
    people: List[Person],
    previous_draw: Optional[Dict[str, str]] = None,
    seed: Optional[int] = None,
) -> Dict[str, str]:
    """Generate a valid gift-exchange assignment mapping giver -> recipient.

    Args:
        people: List of Person objects (2 to 20 people).
        previous_draw: Optional assignment from the immediately preceding run.
            When provided, the solver tries to produce a different valid draw
            so clicking "Rerun" gives a fresh result whenever another exists.
        seed: Optional random seed for reproducible testing.

    Returns:
        Dictionary mapping each giver's normalized name to their recipient's name.

    Raises:
        ExchangeError: If inputs are invalid or no valid assignment exists.
    """
    names, exclusions = build_exclusions(people)
    allowed: Dict[str, List[str]] = {
        name: [other for other in names if other not in exclusions[name]]
        for name in names
    }

    # Quick pre-check before searching.
    for name in names:
        if not allowed[name]:
            raise ExchangeError(_diagnose_impossibility(names, allowed))

    rng = random.Random(seed)

    # If the user clicked Rerun, try first to find an assignment different from
    # the one currently shown on screen.
    if previous_draw:
        normalized_prev = {
            normalize_name(k): normalize_name(v) for k, v in previous_draw.items()
        }
        fresh = _solve_assignment(names, allowed, rng, avoid_exact=normalized_prev)
        if fresh is not None:
            return {name: fresh[name] for name in names}

    result = _solve_assignment(names, allowed, rng)
    if result is None:
        raise ExchangeError(_diagnose_impossibility(names, allowed))

    return {name: result[name] for name in names}


def sample_family() -> List[Person]:
    """Return a realistic 8-person multi-generational sample family."""
    return [
        Person(name="Elena", spouse="Marcus", children=["Sofia", "Liam"]),
        Person(name="Marcus", spouse="Elena", children=["Sofia", "Liam"]),
        Person(name="Sofia", spouse="Noah", children=["Maya"]),
        Person(name="Noah", spouse="Sofia", children=["Maya"]),
        Person(name="Liam", spouse="Chloe", children=[]),
        Person(name="Chloe", spouse="Liam", children=[]),
        Person(name="Maya", spouse=None, children=[]),
        Person(name="Grandma Rose", spouse=None, children=["Elena"]),
    ]
