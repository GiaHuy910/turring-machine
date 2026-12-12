from dataclasses import dataclass, field
from enum import Enum

from .model import TMDefinition
from .step_executor import StepExecutor
from .tape import BLANK, Tape

DEFAULT_MAX_STEPS = 10_000

class Status(str, Enum):
    ACCEPTED = "ACCEPTED"
    REJECTED = "REJECTED"
    HALTED = "HALTED"
    TIMEOUT = "TIMEOUT"

@dataclass
class RunResult:
    status: Status
    reason: str
    final_state: str
    steps: int
    output: str
    trace: list = field(default_factory=list)
    input: str = ""
    initial_tape: dict | None = None

    @property
    def accepted(self) -> bool:
        return self.status is Status.ACCEPTED

@dataclass
class BatchEntry:
    word: str
    result: RunResult | None = None
    error: str | None = None

def run(tm: TMDefinition, tape: Tape, max_steps: int = DEFAULT_MAX_STEPS,
        on_step=None, word: str = "") -> RunResult:
    if max_steps < 0:
        raise ValueError("max_steps phải >= 0")

    engine = StepExecutor(tm.lookup)
    state = tm.start
    steps = 0
    initial_tape = tape.shot()

    def finish(status: Status, reason: str) -> RunResult:
        return RunResult(status, reason, state, steps, tape.content(),
                         engine.trace, word, initial_tape)

    while True:
        if tm.is_accept(state):
            return finish(Status.ACCEPTED, f"Đạt trạng thái chấp nhận {state!r}")
        if tm.is_reject(state):
            return finish(Status.REJECTED, f"Đạt trạng thái từ chối {state!r}")
        if steps >= max_steps:
            return finish(Status.TIMEOUT, f"Vượt giới hạn {max_steps} bước mà chưa dừng")

        result = engine.step(steps + 1, tape, state)
        entry = result["trace_entry"]
        if on_step:
            on_step(entry)
        if not result["has_transition"]:
            return finish(Status.HALTED,
                        f"Không có luật cho ({state!r}, {entry['read_symbol']!r}) "
                        f"và {state!r} không phải trạng thái chấp nhận")
        steps += 1
        state = result["next_state"]


def run_word(tm: TMDefinition, word: str, max_steps: int = DEFAULT_MAX_STEPS,
             on_step=None) -> RunResult:
    bad = tm.invalid_symbols(word)
    if bad:
        raise ValueError(f"Input chứa ký tự không thuộc bảng chữ cái đầu vào: {bad}")
    return run(tm, Tape(word), max_steps, on_step, word)


def run_many(tm: TMDefinition, words, max_steps: int = DEFAULT_MAX_STEPS) -> list[BatchEntry]:
    entries = []
    for word in words:
        try:
            entries.append(BatchEntry(word, run_word(tm, word, max_steps)))
        except ValueError as e:
            entries.append(BatchEntry(word, error=str(e)))
    return entries

def format_tape(snap: dict) -> str:
    cells, head = snap["cells"], snap["head"]
    used = [i for i, c in enumerate(cells) if c != BLANK] + [head]
    return "".join(f"[{cells[i]}]" if i == head else cells[i]
                   for i in range(min(used), max(used) + 1))

def format_step(e: dict) -> str:
    tape = format_tape(e["tape_snapshot"])
    if not e["has_transition"]:
        return f"{e['step']:>4}  {e['state_before']}: đọc {e['read_symbol']!r}, không có luật | {tape}"
    return (f"{e['step']:>4}  {e['state_before']} -> {e['state_after']}: đọc {e['read_symbol']!r}, "
            f"ghi {e['write_symbol']!r}, {e['direction']} | {tape}")

def format_trace(result: RunResult) -> str:
    lines = []
    if result.initial_tape:
        lines.append(f"{0:>4}  băng ban đầu | {format_tape(result.initial_tape)}")
    lines += [format_step(e) for e in result.trace]
    lines.append(f"=> {result.status.value}: {result.reason} ({result.steps} bước)")
    return "\n".join(lines)

def format_batch(entries: list[BatchEntry]) -> str:
    lines = [f"{'#':>3}  {'Input':<20} {'Kết quả':<10} {'Bước':>5}  Băng cuối"]
    for i, e in enumerate(entries, 1):
        word = e.word or "(rỗng)"
        if e.error:
            lines.append(f"{i:>3}  {word:<20} {'INVALID':<10} {'-':>5}  {e.error}")
        else:
            r = e.result
            lines.append(f"{i:>3}  {word:<20} {r.status.value:<10} {r.steps:>5}  {r.output or '(rỗng)'}")
    accepted = sum(1 for e in entries if e.result and e.result.accepted)
    lines.append(f"Tổng: {len(entries)} input, {accepted} được chấp nhận")
    return "\n".join(lines)