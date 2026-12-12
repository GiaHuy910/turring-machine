"""TV2: module State & Transition (mô hình hình thức của máy Turing).

M = (Q, Sigma, Gamma, delta, q0, blank, F)
  Q       -> states            Sigma -> input_alphabet
  Gamma   -> tape_alphabet     q0    -> start
  blank   -> blank             F     -> accept
  delta   -> delta: {(state, symbol): Transition(next_state, write, move)}

Module chỉ LƯU và TRA CỨU. Không chạy máy (step/run là việc của TV3).
"""
from typing import NamedTuple

from .tape import BLANK

MOVES = ("L", "R", "S")


class Transition(NamedTuple):
    next_state: str
    write: str
    move: str  # "L", "R" hoặc "S"


class TMDefinition:
    def __init__(self, states, input_alphabet, tape_alphabet, start, accept, delta,
                 blank=BLANK, name="", reject=()):
        self.name = name
        self.states = set(states)
        self.input_alphabet = set(input_alphabet)
        self.tape_alphabet = set(tape_alphabet)
        self.start = start
        self.accept = set(accept)
        self.reject = set(reject)
        self.blank = blank
        self.delta = {}
        errors = []
        for key, rule in dict(delta).items():
            if not (isinstance(key, tuple) and len(key) == 2 and isinstance(rule, tuple) and len(rule) == 3):
                errors.append(f"Luật sai dạng: {key!r} -> {rule!r}")
            else:
                self.delta[key] = Transition(*rule)
        errors += self.validate()
        if errors:
            raise ValueError("Cấu hình máy không hợp lệ:\n- " + "\n- ".join(errors))

    def validate(self):
        """Trả về danh sách lỗi cấu hình (rỗng nếu hợp lệ)."""
        e = []
        if self.start not in self.states:
            e.append(f"Trạng thái đầu {self.start!r} không thuộc Q")
        if not self.accept:
            e.append("Tập trạng thái kết thúc F rỗng")
        if not self.reject <= self.states:
            e.append(f"Tập reject chứa state không thuộc Q: {sorted(self.reject - self.states)}")
        if self.accept & self.reject:
            e.append(f"State vừa accept vừa reject: {sorted(self.accept & self.reject)}")
        if not self.accept <= self.states:
            e.append(f"F chứa state không thuộc Q: {sorted(self.accept - self.states)}")
        if self.blank not in self.tape_alphabet:
            e.append("Ký tự trống không thuộc bảng chữ cái băng")
        if self.blank in self.input_alphabet:
            e.append("Ký tự trống không được nằm trong bảng chữ cái đầu vào")
        if not self.input_alphabet <= self.tape_alphabet:
            e.append("Bảng chữ cái đầu vào phải là tập con của bảng chữ cái băng")
        for (state, symbol), t in self.delta.items():
            where = f"Luật ({state}, {symbol}) -> {tuple(t)}"
            if state not in self.states:
                e.append(f"{where}: state nguồn không thuộc Q")
            if state in self.accept or state in self.reject:
                e.append(f"{where}: state kết thúc (accept/reject) không được có luật đi ra")
            if symbol not in self.tape_alphabet:
                e.append(f"{where}: ký hiệu đọc không thuộc bảng chữ cái băng")
            if t.next_state not in self.states:
                e.append(f"{where}: state đích không thuộc Q")
            if t.write not in self.tape_alphabet:
                e.append(f"{where}: ký hiệu ghi không thuộc bảng chữ cái băng")
            if t.move not in MOVES:
                e.append(f"{where}: hướng {t.move!r} không hợp lệ (cần L, R hoặc S)")
        return e

    # ---- Giao diện công khai cho TV3 / TV4 ----
    def lookup(self, state, symbol):
        """Tra luật theo (state hiện tại, ký hiệu đang đọc).
        Trả về Transition(next_state, write, move) hoặc None nếu không có luật."""
        return self.delta.get((state, symbol))

    def is_accept(self, state):
        return state in self.accept

    def is_reject(self, state):
        return state in self.reject

    def invalid_symbols(self, word):
        """Các ký tự của word không thuộc bảng chữ cái đầu vào (rỗng nếu hợp lệ)."""
        return sorted(set(word) - self.input_alphabet)

    def transitions(self):
        """Duyệt toàn bộ luật: (state, symbol, Transition). Dùng để vẽ sơ đồ/bảng."""
        for (state, symbol), t in sorted(self.delta.items()):
            yield state, symbol, t
