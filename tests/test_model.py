"""Test module State & Transition + máy minh họa 1 (a^n b^n c^n).
Chạy: PYTHONPATH=src python -m unittest discover tests   (hoặc uv run python -m unittest)
"""
import csv
import os
import unittest

from be.machines import ANBNCN
from be.model import TMDefinition, Transition
from be.tape import BLANK

HERE = os.path.dirname(__file__)


def expected(word):
    """Kết quả mong đợi tính độc lập từ định nghĩa ngôn ngữ (không dùng máy)."""
    if set(word) - {"a", "b", "c"}:
        return "INVALID_INPUT"
    n = len(word) // 3
    return "ACCEPT" if len(word) % 3 == 0 and word == "a" * n + "b" * n + "c" * n else "REJECT"


def simulate(tm, word, limit=10000):
    """CHỈ DÙNG TRONG TEST để kiểm chứng bảng chuyển; không phải code của module."""
    cells, head, state, steps = dict(enumerate(word)), 0, tm.start, 0
    while steps < limit:
        if tm.is_accept(state):
            return "ACCEPT"
        t = tm.lookup(state, cells.get(head, BLANK))
        if t is None:
            return "REJECT"
        cells[head] = t.write
        state, head, steps = t.next_state, head + {"L": -1, "R": 1, "S": 0}[t.move], steps + 1
    return "STEP_LIMIT"


def small(**over):
    cfg = dict(states={"s", "f"}, input_alphabet={"a"}, tape_alphabet={"a", BLANK},
               start="s", accept={"f"}, delta={("s", "a"): ("f", "a", "R")})
    cfg.update(over)
    return TMDefinition(**cfg)


class TestLookup(unittest.TestCase):
    def test_rule_exists(self):
        self.assertEqual(ANBNCN.lookup("q0", "a"), Transition("q1", "X", "R"))
        self.assertEqual(ANBNCN.lookup("q3", "X"), Transition("q0", "X", "R"))
        self.assertEqual(ANBNCN.lookup("q0", BLANK), Transition("qacc", BLANK, "S"))

    def test_rule_missing(self):
        self.assertIsNone(ANBNCN.lookup("q0", "b"))
        self.assertIsNone(ANBNCN.lookup("q2", "a"))
        self.assertIsNone(ANBNCN.lookup("qacc", "a"))
        self.assertIsNone(ANBNCN.lookup("khong_co", "a"))

    def test_start_accept(self):
        self.assertEqual(ANBNCN.start, "q0")
        self.assertTrue(ANBNCN.is_accept("qacc"))
        self.assertFalse(ANBNCN.is_accept("q0"))

    def test_invalid_symbols(self):
        self.assertEqual(ANBNCN.invalid_symbols("aabbcc"), [])
        self.assertEqual(ANBNCN.invalid_symbols("abdx"), ["d", "x"])

    def test_trace_abc(self):
        """Đối chiếu từng bước tra luật với vết chạy viết tay của chuỗi 'abc'."""
        trace = [("q0", "a", ("q1", "X", "R")), ("q1", "b", ("q2", "Y", "R")),
                 ("q2", "c", ("q3", "Z", "L")), ("q3", "Y", ("q3", "Y", "L")),
                 ("q3", "X", ("q0", "X", "R")), ("q0", "Y", ("q4", "Y", "R")),
                 ("q4", "Z", ("q4", "Z", "R")), ("q4", BLANK, ("qacc", BLANK, "S"))]
        for state, sym, rule in trace:
            self.assertEqual(tuple(ANBNCN.lookup(state, sym)), rule, (state, sym))

    def test_transitions_count(self):
        self.assertEqual(len(list(ANBNCN.transitions())), 17)


class TestValidation(unittest.TestCase):
    def test_valid(self):
        small()

    def bad(self, **over):
        with self.assertRaises(ValueError):
            small(**over)

    def test_start_not_in_states(self): self.bad(start="zzz")
    def test_no_accept(self): self.bad(accept=set())
    def test_accept_not_in_states(self): self.bad(accept={"nope"})
    def test_blank_not_in_tape(self): self.bad(tape_alphabet={"a"})
    def test_blank_in_input(self): self.bad(input_alphabet={"a", BLANK})
    def test_input_not_subset(self): self.bad(input_alphabet={"a", "z"})
    def test_next_state_unknown(self): self.bad(delta={("s", "a"): ("zzz", "a", "R")})
    def test_write_not_in_tape(self): self.bad(delta={("s", "a"): ("f", "q", "R")})
    def test_read_not_in_tape(self): self.bad(delta={("s", "q"): ("f", "a", "R")})
    def test_bad_move(self): self.bad(delta={("s", "a"): ("f", "a", "X")})
    def test_bad_shape(self): self.bad(delta={("s", "a"): ("f", "a")})
    def test_rule_out_of_accept(self): self.bad(delta={("f", "a"): ("s", "a", "R")})

    def test_all_errors_reported(self):
        with self.assertRaises(ValueError) as cm:
            small(start="zzz", accept=set())
        self.assertIn("đầu", str(cm.exception))
        self.assertIn("rỗng", str(cm.exception))


class TestMachine1(unittest.TestCase):
    CASES = ["", "abc", "aabbcc", "aaabbbccc", "aaaaabbbbbccccc",
             "a", "b", "c", "ab", "abcc", "aabbc", "aabcc", "abbcc", "acb", "cba", "bca",
             "abcabc", "aabbccc", "cabc", "aabbcca", "abd", "ABC", "a b c"]

    def test_machine_matches_language(self):
        for w in self.CASES:
            want = expected(w)
            if want == "INVALID_INPUT":
                self.assertTrue(ANBNCN.invalid_symbols(w), w)
            else:
                self.assertEqual(simulate(ANBNCN, w), want, repr(w))

    def test_expected_csv_in_sync(self):
        """tests/anbncn_expected.csv (gửi TV4) phải khớp với mô hình."""
        with open(os.path.join(HERE, "anbncn_expected.csv"), encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 20)
        for r in rows:
            self.assertEqual(r["expected"], expected(r["input"]), r)
            if r["expected"] != "INVALID_INPUT":
                self.assertEqual(simulate(ANBNCN, r["input"]), r["expected"], r)


if __name__ == "__main__":
    unittest.main()
