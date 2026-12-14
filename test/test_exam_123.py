import itertools
import re

import pytest

from be.model import TMDefinition
from be.run_controller import Status, run_many, run_word
from be.tape import BLANK

EXAM_123 = TMDefinition(
    name="1^n 2 3^m (n>=m>=1)",
    states={f"q{i}" for i in range(10)},
    input_alphabet={"1", "2", "3"},
    tape_alphabet={"1", "2", "3", "x", "y", BLANK},
    start="q0",
    accept={"q8"},
    delta={
        ('q0', '1'): ('q2', '1', 'S'),
        ('q1', '1'): ('q2', '1', 'S'),
        ('q1', '2'): ('q7', '2', 'R'),
        ('q1', 'x'): ('q1', 'x', 'R'),
        ('q2', '1'): ('q3', 'x', 'R'),
        ('q3', '1'): ('q3', '1', 'R'),
        ('q3', '2'): ('q4', '2', 'R'),
        ('q4', '3'): ('q5', 'y', 'R'),
        ('q4', 'y'): ('q9', 'y', 'R'),
        ('q5', '3'): ('q5', '3', 'R'),
        ('q5', BLANK): ('q6', BLANK, 'L'),
        ('q6', '1'): ('q6', '1', 'L'),
        ('q6', '2'): ('q6', '2', 'L'),
        ('q6', '3'): ('q6', '3', 'L'),
        ('q6', BLANK): ('q1', BLANK, 'R'),
        ('q6', 'x'): ('q6', 'x', 'L'),
        ('q6', 'y'): ('q6', 'y', 'L'),
        ('q7', BLANK): ('q8', BLANK, 'S'),
        ('q7', 'y'): ('q7', 'y', 'R'),
        ('q9', '3'): ('q5', 'y', 'R'),
        ('q9', BLANK): ('q8', BLANK, 'S'),
        ('q9', 'y'): ('q9', 'y', 'R'),
    },
)

MAX_STEPS = 20_000


def in_language(word):
    m = re.fullmatch(r"(1+)2(3+)", word)
    return bool(m) and len(m.group(1)) >= len(m.group(2))


@pytest.mark.parametrize("n, m", [(n, m) for n in range(1, 7) for m in range(1, n + 1)])
def test_accepts_n_ge_m_ge_1(n, m):
    assert run_word(EXAM_123, "1" * n + "2" + "3" * m, MAX_STEPS).status is Status.ACCEPTED


@pytest.mark.parametrize("n, m", [(n, m) for m in range(2, 7) for n in range(1, m)])
def test_rejects_n_less_than_m(n, m):
    assert run_word(EXAM_123, "1" * n + "2" + "3" * m, MAX_STEPS).status is Status.HALTED


@pytest.mark.parametrize("word", ["2", "12", "112", "1112", "23", "233"])
def test_rejects_when_n_or_m_is_zero(word):
    assert run_word(EXAM_123, word, MAX_STEPS).status is Status.HALTED


@pytest.mark.parametrize("word", ["", "1", "3", "21", "132", "1213", "12321", "1233 21".replace(" ", ""), "11223", "3 12".replace(" ", "")])
def test_rejects_malformed_words(word):
    assert run_word(EXAM_123, word, MAX_STEPS).status is Status.HALTED


@pytest.mark.parametrize("word", ["4", "1a2", "1 2"])
def test_invalid_symbol_raises(word):
    with pytest.raises(ValueError):
        run_word(EXAM_123, word)


def test_all_words_up_to_length_10():
    for length in range(11):
        for letters in itertools.product("123", repeat=length):
            word = "".join(letters)
            r = run_word(EXAM_123, word, MAX_STEPS)
            assert r.status is not Status.TIMEOUT, word
            assert r.accepted == in_language(word), word


def test_timeout_when_limit_too_small():
    assert run_word(EXAM_123, "1111233", max_steps=10).status is Status.TIMEOUT


def test_batch_run():
    entries = run_many(EXAM_123, ["1123", "12", "123", "4"], MAX_STEPS)
    assert [e.result.status if e.result else None for e in entries] == [
        Status.ACCEPTED, Status.HALTED, Status.ACCEPTED, None]