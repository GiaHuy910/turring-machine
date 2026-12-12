""" 
Luồng:
1 Nhận Tape và State hiện tại
2 Đọc ký hiệu tại vị trí Head
3 Gửi State và ký hiệu đọc được để tra Transition
4 Nhận luật chuyển
5 Kiểm tra luật chuyển, rẽ nhánh xử lý
    5a k có luật chuyển, giữ nguyên tape, head, state hiện tại, bỏ qua bước 6 và 7
    5b có luật chuyển
6 Ghi kí hiệu mới lên Tape
7 Di chuyển Head theo hướng quy định và cập nhật State mới
8 Ghi nhận lịch sử bước vào Trace
9 Trả kết quả
"""

from .model import MOVES, TMDefinition, Transition
from .tape import Tape

class StepExecutor:
    """Thực thi từng bước tính toán của máy Turing và ghi trace."""
    def __init__(self, transition_lookup):
        """
        transition_lookup: callable nhận (current_state, read_symbol)
        và trả về Transition(next_state, write, move) hoặc None.
        Ví dụ truyền vào: tm.lookup
        """
        self.transition_lookup = transition_lookup
        self.trace = []

    def reset_trace(self):
        self.trace = []

    def fetch_transition(self, tape: Tape, current_state: str):
        # Bước 2: Đọc ký hiệu tại vị trí Head
        read_symbol = tape.read()

        # Bước 3 & 4: Gửi (state, ký hiệu) để tra cứu và nhận luật chuyển
        transition = self.transition_lookup(current_state, read_symbol)
        return read_symbol, transition

    def execute_no_transition(
        self, step_index: int, tape: Tape, current_state: str, read_symbol: str
    ):
        # Nhánh 5a: Không có luật chuyển -> giữ nguyên tape, head, state hiện tại;
        # bỏ qua bước 6 và bước 7.
        snapshot_after = tape.shot()

        # Bước 8: Ghi nhận lịch sử bước vào Trace
        trace_entry = {
            "step": step_index,
            "has_transition": False,
            "state_before": current_state,
            "state_after": current_state,
            "read_symbol": read_symbol,
            "write_symbol": None,
            "direction": None,
            "transition": None,
            "tape_snapshot": snapshot_after,
        }
        self.trace.append(trace_entry)

        # Bước 9: Trả kết quả
        return {
            "has_transition": False,
            "next_state": current_state,
            "trace_entry": trace_entry,
        }

    def execute_with_transition(
        self,
        step_index: int,
        tape: Tape,
        current_state: str,
        read_symbol: str,
        transition: Transition,
    ):
        # Nhánh 5b: Có luật chuyển -> Transition(next_state, write, move)
        # Lưu ý: next_state lấy từ transition.next_state, không lấy từ hướng di chuyển
        write_symbol = transition.write
        direction = transition.move
        next_state = transition.next_state

        if direction not in MOVES:
            raise ValueError(
                f"Hướng di chuyển không hợp lệ: {direction!r} (chỉ hỗ trợ {MOVES})"
            )

        # Bước 6: Ghi ký hiệu mới lên Tape
        tape.write(write_symbol)

        # Bước 7: Di chuyển Head theo hướng quy định ("L", "R", hoặc "S") và cập nhật State mới
        tape.move(direction)
        snapshot_after = tape.shot()

        # Bước 8: Ghi nhận lịch sử bước vào Trace
        trace_entry = {
            "step": step_index,
            "has_transition": True,
            "state_before": current_state,
            "state_after": next_state,
            "read_symbol": read_symbol,
            "write_symbol": write_symbol,
            "direction": direction,
            "transition": transition,
            "tape_snapshot": snapshot_after,
        }
        self.trace.append(trace_entry)

        # Bước 9: Trả kết quả
        return {
            "has_transition": True,
            "next_state": next_state,
            "trace_entry": trace_entry,
        }

    def step(self, step_index: int, tape: Tape, current_state: str):
        # Bước 2, 3, 4: Đọc ký hiệu và tra Transition
        read_symbol, transition = self.fetch_transition(tape, current_state)

        # Bước 5: Kiểm tra luật chuyển và rẽ nhánh xử lý (5a hoặc 5b)
        if transition is None:
            return self.execute_no_transition(
                step_index, tape, current_state, read_symbol
            )

        return self.execute_with_transition(
            step_index, tape, current_state, read_symbol, transition
        )


# def run_machine(
#     tm: TMDefinition,
#     tape: Tape,
#     max_steps: int = 1000,
#     executor: StepExecutor | None = None,
# ):
#     """
#     Vòng lặp chạy nhiều bước cho máy Turing, có giới hạn bước để chống lặp vô hạn.
#     Trả về dict tổng kết trạng thái dừng, số bước, output và trace.
#     """
#     if max_steps < 0:
#         raise ValueError("max_steps phải >= 0")

#     exec_engine = executor or StepExecutor(tm.lookup)
#     current_state = tm.start
#     steps_executed = 0

#     # Nếu ngay từ trạng thái khởi đầu đã thuộc tập accept và không có luật đi ra
#     if tm.is_accept(current_state) and tm.lookup(current_state, tape.read()) is None:
#         return {
#             "status": "ACCEPTED",
#             "final_state": current_state,
#             "steps": 0,
#             "output": tape.content(),
#             "trace": exec_engine.trace,
#         }

#     for step_index in range(1, max_steps + 1):
#         # Nếu đã vào trạng thái accept và không còn luật chuyển tiếp thì dừng ACCEPTED
#         if tm.is_accept(current_state) and tm.lookup(current_state, tape.read()) is None:
#             return {
#                 "status": "ACCEPTED",
#                 "final_state": current_state,
#                 "steps": steps_executed,
#                 "output": tape.content(),
#                 "trace": exec_engine.trace,
#             }

#         result = exec_engine.step(step_index, tape, current_state)
#         steps_executed = step_index
#         current_state = result["next_state"]

#         # Nhánh 5a: không có luật chuyển -> máy dừng (halt)
#         if not result["has_transition"]:
#             status = "ACCEPTED" if tm.is_accept(current_state) else "HALTED_NO_TRANSITION"
#             return {
#                 "status": status,
#                 "final_state": current_state,
#                 "steps": steps_executed,
#                 "output": tape.content(),
#                 "trace": exec_engine.trace,
#             }

#         # Nếu vừa chuyển sang trạng thái accept và không còn luật nào nữa
#         if tm.is_accept(current_state) and tm.lookup(current_state, tape.read()) is None:
#             return {
#                 "status": "ACCEPTED",
#                 "final_state": current_state,
#                 "steps": steps_executed,
#                 "output": tape.content(),
#                 "trace": exec_engine.trace,
#             }

#     # Chạm ngưỡng max_steps -> ngắt để chống lặp vô hạn (ví dụ bài toán ping-pong / loop)
#     return {
#         "status": "MAX_STEPS_EXCEEDED",
#         "final_state": current_state,
#         "steps": steps_executed,
#         "output": tape.content(),
#         "trace": exec_engine.trace,
#     }