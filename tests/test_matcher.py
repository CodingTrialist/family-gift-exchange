"""Unit tests for the Family Gift Exchange matching engine."""

import unittest

from matcher import (
    MAX_PARTICIPANTS,
    ExchangeError,
    Person,
    build_exclusions,
    generate_exchange,
    sample_family,
)


class TestGiftExchangeMatcher(unittest.TestCase):
    def assert_valid_assignment(self, people, assignment):
        names, exclusions = build_exclusions(people)
        self.assertEqual(set(assignment.keys()), set(names))
        self.assertEqual(set(assignment.values()), set(names))
        for giver, receiver in assignment.items():
            self.assertNotIn(
                receiver,
                exclusions[giver],
                f"Invalid pair {giver} -> {receiver}",
            )

    def test_sample_family_multiple_runs(self):
        people = sample_family()
        for seed in range(25):
            draw = generate_exchange(people, seed=seed)
            self.assert_valid_assignment(people, draw)

    def test_spouse_rule_is_bidirectional(self):
        # Even if only Alice specifies Bob as spouse, Bob cannot give to Alice.
        people = [
            Person("Alice", spouse="Bob"),
            Person("Bob"),
            Person("Carol", spouse="Dave"),
            Person("Dave"),
        ]
        for seed in range(20):
            draw = generate_exchange(people, seed=seed)
            self.assert_valid_assignment(people, draw)
            self.assertNotEqual(draw["Alice"], "Bob")
            self.assertNotEqual(draw["Bob"], "Alice")
            self.assertNotEqual(draw["Carol"], "Dave")
            self.assertNotEqual(draw["Dave"], "Carol")

    def test_parent_child_rule_is_bidirectional(self):
        people = [
            Person("Mom", spouse="Dad", children=["Kid"]),
            Person("Dad", spouse="Mom", children=["Kid"]),
            Person("Kid"),
            Person("Aunt", spouse="Uncle", children=["Cousin"]),
            Person("Uncle", spouse="Aunt", children=["Cousin"]),
            Person("Cousin"),
        ]
        for seed in range(30):
            draw = generate_exchange(people, seed=seed)
            self.assert_valid_assignment(people, draw)
            self.assertNotEqual(draw["Mom"], "Kid")
            self.assertNotEqual(draw["Kid"], "Mom")
            self.assertNotEqual(draw["Dad"], "Kid")
            self.assertNotEqual(draw["Kid"], "Dad")

    def test_last_year_rule_is_directional(self):
        # 3 people: A gave to B last year. Only valid cycle is A->C->B->A,
        # which allows B->A (directional) while forbidding A->B.
        people = [
            Person("A", last_year_recipient="B"),
            Person("B"),
            Person("C"),
        ]
        draw = generate_exchange(people, seed=42)
        self.assertEqual(draw, {"A": "C", "C": "B", "B": "A"})

    def test_rerun_avoids_identical_draw_when_alternative_exists(self):
        people = [
            Person("A"),
            Person("B"),
            Person("C"),
            Person("D"),
        ]
        first = generate_exchange(people, seed=1)
        second = generate_exchange(people, previous_draw=first, seed=1)
        self.assert_valid_assignment(people, second)
        self.assertNotEqual(first, second)

    def test_max_20_participants_with_dense_constraints(self):
        # 5 nuclear families of 4 (2 parents + 2 children) = 20 people,
        # each also with a last-year recipient from another family.
        people = []
        for f in range(5):
            p1 = f"ParentA_{f}"
            p2 = f"ParentB_{f}"
            c1 = f"Child1_{f}"
            c2 = f"Child2_{f}"
            next_f = (f + 1) % 5
            people.extend(
                [
                    Person(p1, spouse=p2, children=[c1, c2], last_year_recipient=f"ParentA_{next_f}"),
                    Person(p2, spouse=p1, children=[c1, c2], last_year_recipient=f"ParentB_{next_f}"),
                    Person(c1, last_year_recipient=f"Child1_{next_f}"),
                    Person(c2, last_year_recipient=f"Child2_{next_f}"),
                ]
            )
        self.assertEqual(len(people), MAX_PARTICIPANTS)
        draw = generate_exchange(people, seed=99)
        self.assert_valid_assignment(people, draw)

    def test_over_20_participants_rejected(self):
        people = [Person(f"Person {i}") for i in range(21)]
        with self.assertRaises(ExchangeError):
            generate_exchange(people)

    def test_fewer_than_2_participants_rejected(self):
        with self.assertRaises(ExchangeError):
            generate_exchange([Person("Solo")])

    def test_duplicate_names_rejected_case_insensitive(self):
        people = [Person("Sam"), Person("sam"), Person("Alex")]
        with self.assertRaises(ExchangeError):
            generate_exchange(people)

    def test_impossible_configuration_raises_clear_error(self):
        # 2 spouses cannot give to anyone.
        people = [
            Person("Alice", spouse="Bob"),
            Person("Bob", spouse="Alice"),
        ]
        with self.assertRaises(ExchangeError) as ctx:
            generate_exchange(people)
        self.assertIn("No valid draw is possible", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
