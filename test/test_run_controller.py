import itertools
import re

import pytest

from be.machines import ANBNCN
from be.model import TMDefinition
from be.run_controller import (Status, format_batch, format_trace, run, run_many,
                               run_word)
from be.tape import BLANK, Tape

def make_machine(delta, accept=("qa",), reject=(), states=("q0", "qa", "qr"), sigma=("a",)):
    return TMDefinition(states=states, input_alphabet=sigma, tape_alphabet=set(sigma) | {BLANK},
                        start="q0", accept=accept, reject=reject, delta=delta, name="test")

ZERO_ONE = TMDefinition(
    name="0^n 1^m (n,m>0)",
    states={"q0", "q1", "q2", "q3", "q4"},
    input_alphabet={"0", "1"},
    tape_alphabet={"0", "1", BLANK},
    start="q0",
    accept={"q3"},
    reject={"q4"},
    delta={
        ("q0", "0"): ("q1", "0", "R"),
        ("q0", "1"): ("q4", "1", "S"),
        ("q0", BLANK): ("q4", BLANK, "S"),
        ("q1", "0"): ("q1", "0", "R"),
        ("q1", "1"): ("q2", "1", "R"),
        ("q1", BLANK): ("q4", BLANK, "S"),
        ("q2", "1"): ("q2", "1", "R"),
        ("q2", "0"): ("q4", "0", "S"),
        ("q2", BLANK): ("q3", BLANK, "S"),
    },
)

def test_accepted():
    tm = make_machine({("q0", "a"): ("qa", "a", "R")})
    r = run_word(tm, "a")
    assert r.status is Status.ACCEPTED and r.steps == 1 and r.final_state == "qa"

def test_rejected():
    tm = make_machine({("q0", "a"): ("qr", "a", "S")}, reject=("qr",))
    r = run_word(tm, "a")
    assert r.status is Status.REJECTED and r.final_state == "qr"

def test_halted_when_no_transition():
    tm = make_machine({("q0", "a"): ("q0", "a", "R")})
    r = run_word(tm, "aa")
    assert r.status is Status.HALTED and r.steps == 2
    assert r.trace[-1]["has_transition"] is False

def test_timeout_on_infinite_loop():
    tm = make_machine({("q0", "a"): ("q0", "a", "S"), ("q0", BLANK): ("q0", BLANK, "S")})
    r = run_word(tm, "a", max_steps=50)
    assert r.status is Status.TIMEOUT and r.steps == 50

def test_accept_at_exactly_max_steps_is_accepted():
    tm = make_machine({("q0", "a"): ("qa", "a", "R")})
    assert run_word(tm, "a", max_steps=1).status is Status.ACCEPTED

def test_max_steps_zero_is_timeout():
    tm = make_machine({("q0", "a"): ("qa", "a", "R")})
    assert run_word(tm, "a", max_steps=0).status is Status.TIMEOUT

def test_start_state_is_accept():
    tm = make_machine({}, accept=("q0",), states=("q0",))
    r = run_word(tm, "a")
    assert r.status is Status.ACCEPTED and r.steps == 0

def test_halt_step_is_not_counted():
    tm = make_machine({})
    r = run_word(tm, "a")
    assert r.status is Status.HALTED and r.steps == 0 and len(r.trace) == 1

def test_negative_max_steps_raises():
    with pytest.raises(ValueError):
        run(make_machine({}), Tape("a"), max_steps=-1)

def test_invalid_input_symbol_raises():
    with pytest.raises(ValueError):
        run_word(make_machine({}), "ab")

def test_output_is_final_tape():
    tm = make_machine({("q0", "a"): ("q0", "a", "R"), ("q0", BLANK): ("qa", "a", "S")})
    assert run_word(tm, "aa").output == "aaa"

def test_on_step_called_once_per_step():
    seen = []
    r = run_word(ANBNCN, "aabbcc", on_step=seen.append)
    assert len(seen) == r.steps == 23
    assert seen == r.trace

def test_on_step_receives_halt_entry():
    seen = []
    r = run_word(ANBNCN, "b", on_step=seen.append)
    assert r.status is Status.HALTED and r.steps == 0
    assert len(seen) == 1 and seen[0]["has_transition"] is False

def test_first_step_details():
    seen = []
    run_word(ANBNCN, "abc", on_step=seen.append)
    first = seen[0]
    assert (first["state_before"], first["state_after"], first["write_symbol"]) == ("q0", "q1", "X")

def test_run_many_keeps_going_after_invalid_input():
    entries = run_many(ANBNCN, ["abc", "xyz", "", "aab"])
    assert [e.error is not None for e in entries] == [False, True, False, False]
    assert [e.result.status for e in entries if e.result] == [
        Status.ACCEPTED, Status.ACCEPTED, Status.HALTED]

def test_each_run_has_its_own_trace():
    a, b = run_many(ANBNCN, ["abc", "abc"])
    assert a.result.trace is not b.result.trace
    assert a.result.steps == b.result.steps

def test_format_trace_and_batch():
    text = format_trace(run_word(ANBNCN, "abc"))
    assert "[a]bc" in text and "ACCEPTED" in text
    table = format_batch(run_many(ANBNCN, ["abc", "xyz"]))
    assert "INVALID" in table and "1 được chấp nhận" in table

def test_initial_tape_and_input_recorded():
    r = run_word(ANBNCN, "abc")
    assert r.initial_tape["cells"] == ["a", "b", "c"] and r.input == "abc"

@pytest.mark.parametrize("word", ["", "abc", "aabbcc", "aaabbbccc"])
def test_anbncn_accepts(word):
    assert run_word(ANBNCN, word).status is Status.ACCEPTED

@pytest.mark.parametrize("word", ["a", "b", "c", "ab", "abcc", "aabc", "abbc", "cba", "abcabc", "aabbc"])
def test_anbncn_halts(word):
    assert run_word(ANBNCN, word).status is Status.HALTED

def test_anbncn_timeout_on_small_limit():
    assert run_word(ANBNCN, "aaabbbccc", max_steps=5).status is Status.TIMEOUT

def test_anbncn_all_words_up_to_length_9():
    for n in range(10):
        for letters in itertools.product("abc", repeat=n):
            word = "".join(letters)
            k = len(word) // 3
            expected = word == "a" * k + "b" * k + "c" * k
            r = run_word(ANBNCN, word, max_steps=5000)
            assert r.status is not Status.TIMEOUT, word
            assert r.accepted == expected, word

@pytest.mark.parametrize("word", ["01", "0011", "000111", "0111", "0001"])
def test_zero_one_accepts(word):
    r = run_word(ZERO_ONE, word)
    assert r.status is Status.ACCEPTED and r.output == word

@pytest.mark.parametrize("word", ["", "0", "1", "10", "0110", "1100", "0101"])
def test_zero_one_rejects(word):
    assert run_word(ZERO_ONE, word).status is Status.REJECTED

def test_zero_one_all_words_up_to_length_10():
    for n in range(11):
        for letters in itertools.product("01", repeat=n):
            word = "".join(letters)
            r = run_word(ZERO_ONE, word, max_steps=100)
            assert r.status in (Status.ACCEPTED, Status.REJECTED), word
            assert r.accepted == bool(re.fullmatch(r"0+1+", word)), word