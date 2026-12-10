"""In từng bước chạy của máy a^n b^n c^n. Không sửa code nào của dự án.
Dùng: python trace_demo.py aabbcc      (mặc định: aabbcc)
"""
import sys

sys.path.insert(0, "src")
from be.machines import ANBNCN
from be.tape import Tape

word = sys.argv[1] if len(sys.argv) > 1 else "aabbcc"
bad = ANBNCN.invalid_symbols(word)
if bad:
    sys.exit(f"Input có ký tự ngoài bảng chữ cái: {bad}")

tape, state, step = Tape(word), ANBNCN.start, 0
print(f"Input: {word!r}\n")
print(f"{'bước':>4} | {'state':<5} | băng (head trong [ ])")
print(f"{step:>4} | {state:<5} | {tape.display()}")

while step < 200:  # giới hạn an toàn cho script demo
    if ANBNCN.is_accept(state):
        print("\n=> ACCEPT (dừng ở state kết thúc)")
        break
    sym = tape.read()
    rule = ANBNCN.lookup(state, sym)
    if rule is None:
        print(f"\n=> REJECT (không có luật cho ({state}, {sym!r}))")
        break
    print(f"       đọc {sym!r}: ({state},{sym}) -> ({rule.next_state},{rule.write},{rule.move})")
    tape.write(rule.write)
    tape.move(rule.move)
    state, step = rule.next_state, step + 1
    print(f"{step:>4} | {state:<5} | {tape.display()}")
else:
    print("\n=> STEP_LIMIT")
