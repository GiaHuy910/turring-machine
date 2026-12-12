import itertools

import pytest

from be.model import TMDefinition
from be.run_controller import Status, format_trace, run_many, run_word
from be.tape import BLANK

MULTIPLY = TMDefinition(
    name="0^n 1 0^m -> 0^(n*m)",
    states={"q0", "q1", "q2", "q3", "q4", "q5", "q6", "q7", "q8", "q9", "q10", "q11"},
    input_alphabet={"0", "1"},
    tape_alphabet={"0", "1", "x", "y", BLANK},
    start="q0",
    accept={"q10"},
    delta={
        ("q0", "0"): ("q0", "0", "R"),
        ("q0", "1"): ("q11", "1", "R"),
        ("q1", "0"): ("q1", "0", "L"),
        ("q1", "1"): ("q1", "1", "L"),
        ("q1", "x"): ("q1", "x", "L"),
        ("q1", BLANK): ("q2", BLANK, "R"),
        ("q2", "0"): ("q3", "x", "R"),
        ("q2", "1"): ("q8", "1", "R"),
        ("q2", "x"): ("q2", "x", "R"),
        ("q3", "0"): ("q3", "0", "R"),
        ("q3", "1"): ("q4", "1", "R"),
        ("q4", "0"): ("q5", "y", "R"),
        ("q4", "1"): ("q7", "1", "L"),
        ("q4", BLANK): ("q9", BLANK, "L"),
        ("q5", "0"): ("q5", "0", "R"),
        ("q5", "1"): ("q5", "1", "R"),
        ("q5", BLANK): ("q6", "0", "L"),
        ("q6", "0"): ("q6", "0", "L"),
        ("q6", "1"): ("q6", "1", "L"),
        ("q6", "y"): ("q4", "y", "R"),
        ("q7", "0"): ("q7", "0", "L"),
        ("q7", "1"): ("q1", "1", "L"),
        ("q7", "x"): ("q7", "x", "L"),
        ("q7", "y"): ("q7", "0", "L"),
        ("q8", "0"): ("q8", "0", "R"),
        ("q8", "1"): ("q9", BLANK, "L"),
        ("q8", BLANK): ("q9", BLANK, "L"),
        ("q9", "0"): ("q9", BLANK, "L"),
        ("q9", "1"): ("q9", BLANK, "L"),
        ("q9", "x"): ("q9", BLANK, "L"),
        ("q9", BLANK): ("q10", BLANK, "S"),
        ("q11", "0"): ("q11", "0", "R"),
        ("q11", BLANK): ("q1", "1", "L"),
    },
)

MAX_STEPS = 20_000

def product_output(result):
    return result.output.strip(BLANK)

@pytest.mark.parametrize("n, m", list(itertools.product(range(7), repeat=2)))
def test_multiplies_n_by_m(n, m):
    r = run_word(MULTIPLY, "0" * n + "1" + "0" * m, MAX_STEPS)
    assert r.status is Status.ACCEPTED
    assert product_output(r) == "0" * (n * m)

@pytest.mark.parametrize("word, expected", [
    ("1", ""),
    ("010", "0"),
    ("0100", "00"),
    ("001000", "000000"),
    ("00010000", "000000000000"),
])
def test_known_examples(word, expected):
    r = run_word(MULTIPLY, word, MAX_STEPS)
    assert r.status is Status.ACCEPTED and product_output(r) == expected

@pytest.mark.parametrize("word", ["11", "0110", "01101", "1011", "0101", "1100", "0011", "10010", "00100100"])
def test_rejects_words_with_more_than_one_separator(word):
    r = run_word(MULTIPLY, word, MAX_STEPS)
    assert r.status is Status.HALTED

@pytest.mark.parametrize("word", ["", "0", "00", "000"])
def test_rejects_words_without_separator(word):
    assert run_word(MULTIPLY, word, MAX_STEPS).status is Status.HALTED

@pytest.mark.parametrize("word", ["2", "0a1", "01 0", "x"])
def test_invalid_symbol_raises(word):
    with pytest.raises(ValueError):
        run_word(MULTIPLY, word)

def test_all_words_up_to_length_8():
    for length in range(9):
        for letters in itertools.product("01", repeat=length):
            word = "".join(letters)
            ones = word.count("1")
            r = run_word(MULTIPLY, word, MAX_STEPS)
            assert r.status is not Status.TIMEOUT, word
            if ones == 1:
                n = word.index("1")
                m = length - n - 1
                assert r.accepted and product_output(r) == "0" * (n * m), word
            else:
                assert not r.accepted, word

def test_timeout_when_limit_too_small():
    assert run_word(MULTIPLY, "001000", max_steps=10).status is Status.TIMEOUT

def test_step_count_for_0100():
    assert run_word(MULTIPLY, "0100", MAX_STEPS).steps == 42

def test_batch_run_and_trace():
    entries = run_many(MULTIPLY, ["010", "0100", "11", "2"], MAX_STEPS)
    assert [e.result.status if e.result else None for e in entries] == [
        Status.ACCEPTED, Status.ACCEPTED, Status.HALTED, None]
    text = format_trace(entries[0].result)
    assert "ACCEPTED" in text and "q10" in text