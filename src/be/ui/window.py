import math
import tkinter as tk
from tkinter import filedialog
import pygame

try:
    from ..io_json import load_tm_json, save_tm_json
    from ..model import TMDefinition
except ImportError:
    from be.io_json import load_tm_json, save_tm_json
    from be.model import TMDefinition

try:
    from ..run_controller import Status, run_many, run_word
    from ..tape import BLANK
except ImportError:
    from be.run_controller import Status, run_many, run_word
    from be.tape import BLANK


def _point_to_segment_dist(
    px: float, py: float, x1: float, y1: float, x2: float, y2: float
) -> float:
    dx = x2 - x1
    dy = y2 - y1
    len_sq = dx * dx + dy * dy
    if len_sq == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len_sq))
    proj_x = x1 + t * dx
    proj_y = y1 + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def _build_tm_from_canvas(
    nodes: dict[str, tuple[int, int]],
    arrows: list[dict[str, str]],
    accept_states: set[str] | None = None,
    reject_states: set[str] | None = None,
) -> TMDefinition:
    states = sorted(nodes.keys())
    if not states:
        states = ["q0"]
    start_state = "q0" if "q0" in states else states[0]

    delta: dict[tuple[str, str], tuple[str, str, str]] = {}
    input_alphabet: set[str] = set()
    tape_alphabet: set[str] = {BLANK}
    states_with_outgoing: set[str] = set()

    for ar in arrows:
        src = ar.get("from", "")
        dst = ar.get("to", "")
        read_sym = (ar.get("read") or BLANK).strip() or BLANK
        write_sym = (ar.get("write") or BLANK).strip() or BLANK
        move_dir = (ar.get("move") or "S").strip() or "S"
        if src and dst:
            delta[(src, read_sym)] = (dst, write_sym, move_dir)
            states_with_outgoing.add(src)
            tape_alphabet.add(read_sym)
            tape_alphabet.add(write_sym)
            if read_sym != BLANK:
                input_alphabet.add(read_sym)
            if write_sym != BLANK:
                input_alphabet.add(write_sym)

    if accept_states is None:
        sink_states = [s for s in states if s not in states_with_outgoing]
        resolved_accept = {sink_states[0]} if sink_states else {states[-1]}
    else:
        resolved_accept = set(accept_states)

    resolved_reject = set(reject_states) if reject_states is not None else set()

    return TMDefinition(
        name="canvas_tm",
        states=states,
        input_alphabet=sorted(input_alphabet),
        tape_alphabet=sorted(tape_alphabet),
        start=start_state,
        accept=resolved_accept,
        delta=delta,
        blank=BLANK,
        reject=resolved_reject,
    )


def _to_accept_reject(res: object) -> str:
    st = getattr(res, "status", None)
    if st == Status.ACCEPTED or getattr(res, "accepted", False):
        return "accept"
    return "reject"


def _build_trace_steps(tm: TMDefinition, input_str: str) -> tuple[list[dict], str]:
    if tm.input_alphabet:
        invalid_chars = sorted({c for c in input_str if c not in tm.input_alphabet})
        if invalid_chars:
            msg = f"'{input_str}' -> reject (Input chứa ký tự không thuộc bảng chữ cái đầu vào: {invalid_chars})"
            return [
                {
                    "state": "reject",
                    "head": 0,
                    "tape": list(input_str) if input_str else [tm.blank],
                    "msg": msg,
                }
            ], msg

    tape = list(input_str) if input_str else [tm.blank]
    head = 0
    state = tm.start
    steps: list[dict] = [
        {
            "state": state,
            "head": head,
            "tape": list(tape),
            "msg": f"Khởi tạo tại state={state}, head={head}",
        }
    ]

    max_steps = 500
    for _ in range(max_steps):
        if state in tm.accept:
            msg = f"'{input_str}' -> accept"
            steps[-1] = {**steps[-1], "msg": msg}
            return steps, msg
        if state in tm.reject:
            msg = f"'{input_str}' -> reject"
            steps[-1] = {**steps[-1], "msg": msg}
            return steps, msg

        if head < 0:
            tape.insert(0, tm.blank)
            head = 0
        elif head >= len(tape):
            tape.append(tm.blank)

        sym = tape[head]
        rule = tm.delta.get((state, sym))
        if rule is None:
            msg = f"'{input_str}' -> reject (Không có luật cho ({state}, '{sym}'))"
            steps.append(
                {
                    "state": "reject",
                    "head": head,
                    "tape": list(tape),
                    "msg": msg,
                }
            )
            return steps, msg

        next_state, write_sym, move_dir = rule
        tape[head] = write_sym
        if move_dir == "R":
            head += 1
        elif move_dir == "L":
            head -= 1

        if head < 0:
            tape.insert(0, tm.blank)
            head = 0
        elif head >= len(tape):
            tape.append(tm.blank)

        state = next_state
        msg = f"({state}, head={head}): đọc '{sym}' -> ghi '{write_sym}', dịch {move_dir}"
        steps.append(
            {
                "state": state,
                "head": head,
                "tape": list(tape),
                "msg": msg,
            }
        )

    msg = f"'{input_str}' -> dừng sau {max_steps} bước (giới hạn an toàn)"
    return steps, msg


def _draw_tool_icon(
    screen: pygame.Surface, tool_id: str, rect: pygame.Rect, fg: tuple[int, int, int]
) -> None:
    cx, cy = rect.centerx, rect.centery

    if tool_id == "pointer":
        pts = [(cx - 6, cy - 9), (cx - 6, cy + 8), (cx - 1, cy + 3), (cx + 3, cy + 10), (cx + 6, cy + 8), (cx + 2, cy + 1), (cx + 7, cy + 1)]
        pygame.draw.polygon(screen, fg, pts)
    elif tool_id == "node":
        pygame.draw.circle(screen, fg, (cx - 2, cy), 9, 2)
        pygame.draw.line(screen, fg, (cx + 7, cy - 5), (cx + 7, cy + 5), 2)
        pygame.draw.line(screen, fg, (cx + 2, cy), (cx + 12, cy), 2)
    elif tool_id == "arrow":
        pygame.draw.line(screen, fg, (cx - 11, cy), (cx + 9, cy), 2)
        pygame.draw.polygon(screen, fg, [(cx + 11, cy), (cx + 4, cy - 5), (cx + 4, cy + 5)])
    elif tool_id == "eraser":
        poly = [(cx - 9, cy + 4), (cx + 1, cy - 7), (cx + 10, cy + 1), (cx, cy + 10)]
        pygame.draw.polygon(screen, fg, poly, 2)
        pygame.draw.line(screen, fg, (cx - 4, cy - 1), (cx + 5, cy + 6), 2)
    elif tool_id == "accept":
        pygame.draw.circle(screen, fg, (cx, cy), 10, 2)
        pygame.draw.circle(screen, fg, (cx, cy), 5, 2)


def run_ui(width: int = 1000, height: int = 700) -> None:
    pygame.init()

    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("Turing Machine")
    clock = pygame.time.Clock()
    font = pygame.font.SysFont("Times New Roman", 14)

    top_items = [
        ("File", pygame.Rect(10, 4, 60, 26)),
        ("Input", pygame.Rect(76, 4, 66, 26)),
        ("Run", pygame.Rect(148, 4, 60, 26)),
        ("Step", pygame.Rect(214, 4, 64, 26)),
        ("Reset", pygame.Rect(284, 4, 66, 26)),
    ]
    active_menu: str | None = None

    tools = [
        ("pointer", "Con trỏ", pygame.Rect(10, 40, 46, 32)),
        ("node", "Tạo node", pygame.Rect(64, 40, 46, 32)),
        ("arrow", "Kéo mũi tên", pygame.Rect(118, 40, 46, 32)),
        ("eraser", "Cục tẩy", pygame.Rect(172, 40, 46, 32)),
        ("accept", "Kết thúc", pygame.Rect(226, 40, 46, 32)),
    ]
    current_tool = "pointer"

    tm_loaded: TMDefinition | None = None
    canvas_accept_states: set[str] = set()
    step_steps: list[dict] = []
    step_pos: int = -1
    step_target_word: str | None = None

    nodes: dict[str, tuple[int, int]] = {}
    node_radius = 24
    node_counter = 0

    arrows: list[dict[str, str]] = []
    arrow_start: str | None = None

    move_cycle = ["S", "R", "L"]
    pending_arrow: tuple[str, str] | None = None
    input_values = {"read": "", "write": "", "move": "S"}
    active_field = "read"

    box_w, box_h = 320, 185
    box_x = (width - box_w) // 2
    box_y = (height - box_h) // 2
    field_rects = {
        "read": pygame.Rect(box_x + 115, box_y + 22, 180, 28),
        "write": pygame.Rect(box_x + 115, box_y + 58, 180, 28),
        "move": pygame.Rect(box_x + 115, box_y + 94, 180, 28),
    }
    ok_rect = pygame.Rect(box_x + 125, box_y + 136, 80, 32)
    cancel_rect = pygame.Rect(box_x + 215, box_y + 136, 80, 32)

    input_menu_items = [
        ("single", "Nhập 1 chuỗi", pygame.Rect(76, 32, 130, 28)),
        ("batch", "Nhập nhiều chuỗi", pygame.Rect(76, 60, 145, 28)),
    ]

    file_menu_items = [
        ("open", "Mở file...", pygame.Rect(10, 32, 120, 28)),
        ("save", "Lưu file...", pygame.Rect(10, 60, 120, 28)),
    ]

    def _pick_open_path() -> str:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askopenfilename(
            title="Mở file Máy Turing",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        root.destroy()
        return path

    def _pick_save_path() -> str:
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.asksaveasfilename(
            title="Lưu file Máy Turing",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        root.destroy()
        return path

    single_input: str | None = None
    input_dialog_open = False
    single_input_draft = ""

    in_box_w, in_box_h = 320, 140
    in_box_x = (width - in_box_w) // 2
    in_box_y = (height - in_box_h) // 2
    in_field_rect = pygame.Rect(in_box_x + 16, in_box_y + 44, in_box_w - 32, 30)
    in_ok_rect = pygame.Rect(in_box_x + in_box_w - 180, in_box_y + 92, 76, 30)
    in_cancel_rect = pygame.Rect(in_box_x + in_box_w - 92, in_box_y + 92, 76, 30)

    batch_mode = False
    batch_rows: list[tuple[str, str]] = []
    batch_active_row: int = -1
    batch_selected_row: int = -1

    sim_state_label = "(chưa chạy)"
    sim_head_pos = 0
    sim_tape: list[str] = []
    sim_trace_msg = "Trace: sẵn sàng."
    active_graph_state: str | None = None

    bottom_h = 155
    bottom_top = height - bottom_h
    right_panel_w = 290
    view_trace_rect = pygame.Rect(width - right_panel_w + 12, bottom_top - 36, 118, 28)
    dragging_node: str | None = None

    def get_active_word() -> str:
        if batch_mode and 0 <= batch_selected_row < len(batch_rows):
            return batch_rows[batch_selected_row][0]
        if batch_mode and 0 <= batch_active_row < len(batch_rows):
            return batch_rows[batch_active_row][0]
        return single_input if single_input is not None else ""

    def get_resolved_accept_states() -> set[str] | None:
        if canvas_accept_states:
            return set(canvas_accept_states)
        if tm_loaded is not None:
            return set(tm_loaded.accept)
        return None

    def get_resolved_reject_states() -> set[str] | None:
        if tm_loaded is not None:
            return set(tm_loaded.reject)
        return None

    def reset_step_trace() -> None:
        nonlocal step_steps, step_pos, step_target_word
        step_steps = []
        step_pos = -1
        step_target_word = None

    def apply_step_snapshot(cur: dict, word: str) -> None:
        nonlocal sim_state_label, sim_head_pos, sim_tape, sim_trace_msg, active_graph_state
        sim_state_label = str(cur["state"])
        sim_head_pos = int(cur["head"])
        sim_tape = list(cur["tape"])
        sim_trace_msg = (
            f"Trace '{word}' [Step {step_pos + 1}/{len(step_steps)}]: {cur['msg']}"
        )
        active_graph_state = cur["state"] if cur["state"] in nodes else None

    def find_node_at(px: int, py: int) -> str | None:
        for name, (nx, ny) in reversed(list(nodes.items())):
            if math.hypot(px - nx, py - ny) <= node_radius:
                return name
        return None

    def find_arrow_at(px: int, py: int) -> int | None:
        for idx, ar in enumerate(arrows):
            if ar["from"] not in nodes or ar["to"] not in nodes:
                continue
            x1, y1 = nodes[ar["from"]]
            x2, y2 = nodes[ar["to"]]
            if ar["from"] == ar["to"]:
                loop_r = 16
                loop_cx = x1
                loop_cy = y1 - node_radius - loop_r * 0.55
                if abs(math.hypot(px - loop_cx, py - loop_cy) - loop_r) <= 10:
                    return idx
            else:
                if _point_to_segment_dist(px, py, x1, y1, x2, y2) <= 8:
                    return idx
        return None

    def commit_pending_arrow() -> None:
        nonlocal pending_arrow, input_values
        if pending_arrow is None:
            return
        src, dst = pending_arrow
        arrows.append(
            {
                "from": src,
                "to": dst,
                "read": input_values["read"].strip() or BLANK,
                "write": input_values["write"].strip() or BLANK,
                "move": input_values["move"] if input_values["move"] in move_cycle else "S",
            }
        )
        pending_arrow = None
        reset_step_trace()

    def reset_all() -> None:
        nonlocal node_counter, arrow_start, dragging_node, pending_arrow
        nonlocal tm_loaded, single_input, single_input_draft, input_dialog_open
        nonlocal batch_mode, batch_rows, batch_active_row, batch_selected_row
        nonlocal sim_state_label, sim_head_pos, sim_tape, sim_trace_msg, active_graph_state

        nodes.clear()
        arrows.clear()
        canvas_accept_states.clear()
        node_counter = 0
        arrow_start = None
        dragging_node = None
        pending_arrow = None
        tm_loaded = None
        single_input = None
        single_input_draft = ""
        input_dialog_open = False
        batch_mode = False
        batch_rows = []
        batch_active_row = -1
        batch_selected_row = -1
        reset_step_trace()
        sim_state_label = "(chưa chạy)"
        sim_head_pos = 0
        sim_tape = []
        sim_trace_msg = "Trace: đã reset toàn bộ."
        active_graph_state = None
        pygame.key.stop_text_input()

    running = True
    while running:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.MOUSEMOTION:
                if dragging_node is not None and dragging_node in nodes:
                    mx, my = event.pos
                    max_x = (width - right_panel_w if batch_mode else width) - node_radius
                    clamped_x = max(node_radius, min(max_x, mx))
                    clamped_y = max(77 + node_radius, min(bottom_top - node_radius, my))
                    nodes[dragging_node] = (clamped_x, clamped_y)

            elif pending_arrow is not None:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = event.pos
                    if ok_rect.collidepoint(pos):
                        commit_pending_arrow()
                    elif cancel_rect.collidepoint(pos):
                        pending_arrow = None
                    elif field_rects["move"].collidepoint(pos):
                        cur = input_values["move"]
                        nxt = (
                            move_cycle[(move_cycle.index(cur) + 1) % len(move_cycle)]
                            if cur in move_cycle
                            else "S"
                        )
                        input_values["move"] = nxt
                        active_field = "move"
                    elif field_rects["read"].collidepoint(pos):
                        active_field = "read"
                    elif field_rects["write"].collidepoint(pos):
                        active_field = "write"

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        pending_arrow = None
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        commit_pending_arrow()
                    elif event.key == pygame.K_TAB:
                        active_field = "write" if active_field == "read" else "read"
                    elif event.key == pygame.K_BACKSPACE and active_field in ("read", "write"):
                        input_values[active_field] = input_values[active_field][:-1]
                    elif (
                        active_field in ("read", "write")
                        and event.unicode
                        and event.unicode.isprintable()
                    ):
                        if len(input_values[active_field]) < 3:
                            input_values[active_field] += event.unicode

            elif input_dialog_open:
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    pos = event.pos
                    if in_ok_rect.collidepoint(pos):
                        single_input = single_input_draft
                        reset_step_trace()
                        input_dialog_open = False
                        pygame.key.stop_text_input()
                    elif in_cancel_rect.collidepoint(pos):
                        input_dialog_open = False
                        pygame.key.stop_text_input()

                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        input_dialog_open = False
                        pygame.key.stop_text_input()
                    elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        single_input = single_input_draft
                        reset_step_trace()
                        input_dialog_open = False
                        pygame.key.stop_text_input()
                    elif event.key == pygame.K_BACKSPACE:
                        single_input_draft = single_input_draft[:-1]
                    elif event.unicode and event.unicode.isprintable():
                        single_input_draft += event.unicode

            elif batch_mode and batch_active_row >= 0 and event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    batch_active_row = -1
                    pygame.key.stop_text_input()
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_DOWN):
                    if batch_active_row + 1 < len(batch_rows):
                        batch_active_row += 1
                        batch_selected_row = batch_active_row
                        reset_step_trace()
                    elif (77 + 32 + (len(batch_rows) + 1) * 28) <= bottom_top:
                        batch_rows.append(("", ""))
                        batch_active_row = len(batch_rows) - 1
                        batch_selected_row = batch_active_row
                        reset_step_trace()
                elif event.key == pygame.K_UP and batch_active_row > 0:
                    batch_active_row -= 1
                    batch_selected_row = batch_active_row
                    reset_step_trace()
                elif event.key == pygame.K_BACKSPACE:
                    cur_inp, _ = batch_rows[batch_active_row]
                    batch_rows[batch_active_row] = (cur_inp[:-1], "")
                    reset_step_trace()
                elif event.unicode and event.unicode.isprintable():
                    cur_inp, _ = batch_rows[batch_active_row]
                    batch_rows[batch_active_row] = (cur_inp + event.unicode, "")
                    reset_step_trace()

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos

                if active_menu == "File":
                    clicked_file_sub = False
                    for action, _, sub_rect in file_menu_items:
                        if sub_rect.collidepoint(pos):
                            active_menu = None
                            clicked_file_sub = True
                            if action == "open":
                                path = _pick_open_path()
                                if path:
                                    try:
                                        tm_loaded, pos_loaded = load_tm_json(path)
                                        y_offset = 36
                                        min_y = 77 + node_radius + 8
                                        max_y = bottom_top - node_radius - 8
                                        max_x = (width - right_panel_w if batch_mode else width) - node_radius - 8

                                        loaded_nodes: dict[str, tuple[int, int]] = {}
                                        for idx, st in enumerate(sorted(tm_loaded.states)):
                                            if st in pos_loaded:
                                                px, py = pos_loaded[st]
                                                clamped_x = max(node_radius + 8, min(max_x, int(px)))
                                                clamped_y = max(min_y, min(max_y, int(py) + y_offset))
                                                loaded_nodes[st] = (clamped_x, clamped_y)
                                            else:
                                                default_x = max(node_radius + 8, min(max_x, 120 + idx * 110))
                                                default_y = max(min_y, min(max_y, 180 + y_offset))
                                                loaded_nodes[st] = (default_x, default_y)

                                        loaded_arrows: list[dict[str, str]] = []
                                        for st, sym, tr in tm_loaded.transitions():
                                            loaded_arrows.append(
                                                {
                                                    "from": st,
                                                    "to": tr.next_state,
                                                    "read": sym,
                                                    "write": tr.write,
                                                    "move": tr.move,
                                                }
                                            )
                                        nodes = loaded_nodes
                                        arrows = loaded_arrows
                                        canvas_accept_states = set(tm_loaded.accept)
                                        arrow_start = None
                                        dragging_node = None
                                        active_graph_state = None
                                        reset_step_trace()
                                        sim_state_label = "(chưa chạy)"
                                        sim_trace_msg = "Trace: đã mở file Máy Turing."
                                    except Exception as exc:
                                        print(f"Không thể mở file: {exc}")
                            elif action == "save":
                                path = _pick_save_path()
                                if path:
                                    try:
                                        tm_obj = _build_tm_from_canvas(
                                            nodes,
                                            arrows,
                                            accept_states=get_resolved_accept_states(),
                                            reject_states=get_resolved_reject_states(),
                                        )
                                        save_tm_json(tm_obj, path, positions=nodes)
                                    except Exception as exc:
                                        print(f"Không thể lưu file: {exc}")
                            break
                    if clicked_file_sub:
                        continue

                if active_menu == "Input":
                    clicked_input_sub = False
                    for action, _, sub_rect in input_menu_items:
                        if sub_rect.collidepoint(pos):
                            active_menu = None
                            clicked_input_sub = True
                            if action == "single":
                                batch_mode = False
                                batch_active_row = -1
                                batch_selected_row = -1
                                reset_step_trace()
                                single_input_draft = single_input or ""
                                input_dialog_open = True
                                pygame.key.start_text_input()
                            elif action == "batch":
                                batch_mode = True
                                if not batch_rows:
                                    batch_rows = [("", "")]
                                batch_active_row = 0
                                batch_selected_row = 0
                                reset_step_trace()
                                pygame.key.start_text_input()
                            break
                    if clicked_input_sub:
                        continue

                clicked_top = False
                for name, rect in top_items:
                    if rect.collidepoint(pos):
                        clicked_top = True
                        if name == "Run":
                            active_menu = None
                            batch_active_row = -1
                            pygame.key.stop_text_input()
                            tm_to_run = _build_tm_from_canvas(
                                nodes,
                                arrows,
                                accept_states=get_resolved_accept_states(),
                                reject_states=get_resolved_reject_states(),
                            )

                            if batch_mode:
                                words = [
                                    row[0]
                                    for row in batch_rows
                                    if row[0] != "" or len(batch_rows) == 1
                                ]
                                new_rows: list[tuple[str, str]] = []
                                try:
                                    entries = run_many(tm_to_run, words, max_steps=20_000)
                                    for word, entry in zip(words, entries):
                                        res = getattr(entry, "result", entry)
                                        label = _to_accept_reject(res) if res is not None else "reject"
                                        new_rows.append((word, label))
                                except Exception:
                                    for word in words:
                                        try:
                                            res = run_word(tm_to_run, word, max_steps=20_000)
                                            label = _to_accept_reject(res)
                                        except Exception:
                                            label = "reject"
                                        new_rows.append((word, label))

                                batch_rows = new_rows
                                if batch_selected_row >= len(batch_rows):
                                    batch_selected_row = len(batch_rows) - 1
                                sim_trace_msg = f"Trace: đã chạy {len(batch_rows)} chuỗi."
                            else:
                                word = single_input if single_input is not None else ""
                                try:
                                    res = run_word(tm_to_run, word, max_steps=20_000)
                                    verdict = _to_accept_reject(res)
                                    final_state = str(
                                        getattr(res, "state", None)
                                        or getattr(res, "final_state", None)
                                        or tm_to_run.start
                                    )
                                    head_val = int(getattr(res, "head", 0) or 0)
                                    tape_raw = getattr(res, "tape", None)
                                    if isinstance(tape_raw, dict):
                                        min_i = min(tape_raw.keys(), default=0)
                                        max_i = max(tape_raw.keys(), default=max(0, len(word) - 1))
                                        sim_tape = [
                                            str(tape_raw.get(i, BLANK)) for i in range(min_i, max_i + 1)
                                        ]
                                        sim_head_pos = max(0, head_val - min_i)
                                    elif tape_raw:
                                        sim_tape = [str(c) for c in tape_raw]
                                        sim_head_pos = max(0, head_val)
                                    else:
                                        sim_tape = list(word) if word else [BLANK]
                                        sim_head_pos = 0

                                    sim_state_label = final_state
                                    active_graph_state = final_state if final_state in nodes else None
                                    sim_trace_msg = f"Trace: '{word}' -> {verdict} (state={final_state})"
                                except Exception as exc:
                                    verdict = "reject"
                                    sim_state_label = "reject"
                                    active_graph_state = None
                                    sim_tape = list(word) if word else [BLANK]
                                    sim_head_pos = 0
                                    sim_trace_msg = f"Trace: '{word}' -> reject ({exc})"
                        elif name == "Step":
                            active_menu = None
                            batch_active_row = -1
                            pygame.key.stop_text_input()
                            word = get_active_word()
                            if not step_steps or step_target_word != word:
                                tm_to_run = _build_tm_from_canvas(
                                    nodes,
                                    arrows,
                                    accept_states=get_resolved_accept_states(),
                                    reject_states=get_resolved_reject_states(),
                                )
                                step_steps, _ = _build_trace_steps(tm_to_run, word)
                                step_target_word = word
                                step_pos = 0
                            elif step_pos < len(step_steps) - 1:
                                step_pos += 1

                            if step_steps:
                                apply_step_snapshot(step_steps[step_pos], word)
                        elif name == "Reset":
                            active_menu = None
                            reset_all()
                        else:
                            active_menu = None if active_menu == name else name
                        break

                if clicked_top:
                    continue

                clicked_tool = False
                for tool_id, _, rect in tools:
                    if rect.collidepoint(pos):
                        current_tool = tool_id
                        clicked_tool = True
                        break
                if clicked_tool:
                    active_menu = None
                    batch_active_row = -1
                    pygame.key.stop_text_input()
                    continue

                active_menu = None
                canvas_w = width - right_panel_w if batch_mode else width

                if batch_mode:
                    if view_trace_rect.collidepoint(pos):
                        batch_active_row = -1
                        pygame.key.stop_text_input()
                        if 0 <= batch_selected_row < len(batch_rows):
                            word = batch_rows[batch_selected_row][0]
                            tm_to_run = _build_tm_from_canvas(
                                nodes,
                                arrows,
                                accept_states=get_resolved_accept_states(),
                                reject_states=get_resolved_reject_states(),
                            )
                            step_steps, _ = _build_trace_steps(tm_to_run, word)
                            step_target_word = word
                            step_pos = 0 if step_steps else -1
                            if step_steps:
                                apply_step_snapshot(step_steps[step_pos], word)
                        else:
                            sim_trace_msg = "Trace: hãy click chọn một chuỗi trong bảng trước."
                        continue

                    header_h = 32
                    row_h = 28
                    table_top = 77 + header_h
                    mid_x = canvas_w + right_panel_w // 2
                    if canvas_w <= pos[0] < width and table_top <= pos[1] < bottom_top:
                        clicked_idx = (pos[1] - table_top) // row_h
                        if pos[0] < mid_x:
                            while len(batch_rows) <= clicked_idx and (
                                77 + header_h + (len(batch_rows) + 1) * row_h
                            ) <= bottom_top:
                                batch_rows.append(("", ""))
                            if clicked_idx < len(batch_rows):
                                if batch_selected_row != clicked_idx:
                                    reset_step_trace()
                                batch_selected_row = clicked_idx
                                batch_active_row = clicked_idx
                                pygame.key.start_text_input()
                        else:
                            if clicked_idx < len(batch_rows):
                                if batch_selected_row != clicked_idx:
                                    reset_step_trace()
                                batch_selected_row = clicked_idx
                            batch_active_row = -1
                            pygame.key.stop_text_input()
                        continue

                    batch_active_row = -1
                    pygame.key.stop_text_input()

                if 0 <= pos[0] < canvas_w and 77 < pos[1] < bottom_top:
                    if current_tool == "node":
                        if find_node_at(*pos) is None:
                            while f"q{node_counter}" in nodes:
                                node_counter += 1
                            nodes[f"q{node_counter}"] = pos
                            node_counter += 1
                            reset_step_trace()
                    elif current_tool == "pointer":
                        dragging_node = find_node_at(*pos)
                    elif current_tool == "arrow":
                        hit_node = find_node_at(*pos)
                        if hit_node is not None:
                            arrow_start = hit_node
                    elif current_tool == "eraser":
                        hit_node = find_node_at(*pos)
                        if hit_node is not None:
                            del nodes[hit_node]
                            canvas_accept_states.discard(hit_node)
                            arrows = [
                                ar
                                for ar in arrows
                                if ar["from"] != hit_node and ar["to"] != hit_node
                            ]
                            reset_step_trace()
                        else:
                            hit_arrow = find_arrow_at(*pos)
                            if hit_arrow is not None:
                                arrows.pop(hit_arrow)
                                reset_step_trace()
                    elif current_tool == "accept":
                        hit_node = find_node_at(*pos)
                        if hit_node is not None:
                            if hit_node in canvas_accept_states:
                                canvas_accept_states.remove(hit_node)
                            else:
                                canvas_accept_states.add(hit_node)
                            reset_step_trace()

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if dragging_node is not None:
                    dragging_node = None
                if current_tool == "arrow" and arrow_start is not None:
                    end_node = find_node_at(*event.pos)
                    if end_node is not None:
                        pending_arrow = (arrow_start, end_node)
                        input_values = {"read": "", "write": "", "move": "S"}
                        active_field = "read"
                    arrow_start = None

        screen.fill((255, 255, 255))
        canvas_w = width - right_panel_w if batch_mode else width

        # --- VÙNG 3 (DƯỚI CÙNG): KẾT QUẢ TRACE & BĂNG GIẤY (TAPE) ---
        pygame.draw.rect(screen, (248, 250, 252), (0, bottom_top, width, bottom_h))
        pygame.draw.line(screen, (100, 116, 139), (0, bottom_top), (width, bottom_top), 2)

        trace_title = font.render("Kết quả trace:", True, (15, 23, 42))
        screen.blit(trace_title, (14, bottom_top + 10))

        state_str = f"State: {sim_state_label}"
        head_str = f"Head: {sim_head_pos}"
        status_surf = font.render(f"{state_str}   |   {head_str}", True, (51, 65, 85))
        screen.blit(status_surf, (150, bottom_top + 10))

        cell_w, cell_h = 36, 36
        tape_start_x = 14
        tape_y = bottom_top + 42
        tape_source = (
            sim_tape
            if sim_tape
            else (list(get_active_word()) if get_active_word() else [BLANK])
        )

        # Tự tính số ô hiển thị được theo chiều rộng cửa sổ
        avail_w = max(cell_w, width - tape_start_x - 28)
        visible_cells = max(1, avail_w // cell_w)

        # Dịch cửa sổ băng (view_start) sao cho sim_head_pos luôn nằm trong khung nhìn
        half_win = visible_cells // 2
        if len(tape_source) <= visible_cells and 0 <= sim_head_pos < len(tape_source):
            view_start = 0
        else:
            view_start = sim_head_pos - half_win
            # Tránh dư quá nhiều ô trắng nếu dữ liệu ngắn hơn khung nhìn
            max_start = max(0, len(tape_source) - visible_cells)
            if sim_head_pos < len(tape_source):
                view_start = min(view_start, max_start)

        for slot in range(visible_cells):
            tape_idx = view_start + slot
            cx = tape_start_x + slot * cell_w
            rect_cell = pygame.Rect(cx, tape_y, cell_w, cell_h)
            is_head = tape_idx == sim_head_pos

            pygame.draw.rect(
                screen,
                (254, 240, 138) if is_head else (255, 255, 255),
                rect_cell,
            )
            pygame.draw.rect(
                screen,
                (202, 138, 4) if is_head else (148, 163, 184),
                rect_cell,
                2 if is_head else 1,
            )

            ch = (
                tape_source[tape_idx]
                if 0 <= tape_idx < len(tape_source)
                else BLANK
            )
            ch_surf = font.render(ch, True, (15, 23, 42))
            screen.blit(
                ch_surf,
                (
                    rect_cell.centerx - ch_surf.get_width() // 2,
                    rect_cell.centery - ch_surf.get_height() // 2,
                ),
            )

        # Gợi ý trực quan nếu còn ô băng ở bên trái hoặc bên phải khung nhìn
        if view_start > 0:
            left_more = font.render("<", True, (100, 116, 139))
            screen.blit(left_more, (4, tape_y + cell_h // 2 - left_more.get_height() // 2))
        if view_start + visible_cells < len(tape_source):
            right_more = font.render(">", True, (100, 116, 139))
            screen.blit(
                right_more,
                (
                    tape_start_x + visible_cells * cell_w + 4,
                    tape_y + cell_h // 2 - right_more.get_height() // 2,
                ),
            )

        trace_log = font.render(sim_trace_msg, True, (71, 85, 105))
        screen.blit(trace_log, (14, tape_y + cell_h + 12))

        # --- VÙNG 2 (BÊN PHẢI): BẢNG INPUT / RESULT ---
        if batch_mode:
            pygame.draw.rect(
                screen,
                (255, 255, 255),
                (canvas_w, 77, right_panel_w, bottom_top - 77),
            )
            pygame.draw.line(
                screen, (100, 116, 139), (canvas_w, 77), (canvas_w, bottom_top), 2
            )

            header_h = 32
            mid_x = canvas_w + right_panel_w // 2
            pygame.draw.rect(
                screen, (241, 245, 249), (canvas_w, 77, right_panel_w, header_h)
            )
            pygame.draw.line(
                screen,
                (148, 163, 184),
                (canvas_w, 77 + header_h),
                (width, 77 + header_h),
                2,
            )
            pygame.draw.line(
                screen, (148, 163, 184), (mid_x, 77), (mid_x, bottom_top), 2
            )

            in_hdr = font.render("Input", True, (15, 23, 42))
            res_hdr = font.render("Result", True, (15, 23, 42))
            screen.blit(
                in_hdr,
                (
                    canvas_w + (mid_x - canvas_w) // 2 - in_hdr.get_width() // 2,
                    77 + (header_h - in_hdr.get_height()) // 2,
                ),
            )
            screen.blit(
                res_hdr,
                (
                    mid_x + (width - mid_x) // 2 - res_hdr.get_width() // 2,
                    77 + (header_h - res_hdr.get_height()) // 2,
                ),
            )

            row_h = 28
            for idx in range(10):
                ry = 77 + header_h + idx * row_h
                if ry + row_h > bottom_top:
                    break
                if idx == batch_selected_row:
                    pygame.draw.rect(
                        screen,
                        (219, 234, 254),
                        (canvas_w + 1, ry + 1, right_panel_w - 2, row_h - 2),
                    )
                if idx == batch_active_row:
                    pygame.draw.rect(
                        screen,
                        (191, 219, 254),
                        (canvas_w + 1, ry + 1, mid_x - canvas_w - 2, row_h - 2),
                    )
                pygame.draw.line(
                    screen, (226, 232, 240), (canvas_w, ry + row_h), (width, ry + row_h), 1
                )
                if idx < len(batch_rows):
                    inp_val, res_val = batch_rows[idx]
                    screen.blit(
                        font.render(inp_val, True, (15, 23, 42)), (canvas_w + 8, ry + 7)
                    )
                    screen.blit(
                        font.render(res_val, True, (15, 23, 42)), (mid_x + 8, ry + 7)
                    )

            can_view = 0 <= batch_selected_row < len(batch_rows)
            is_hover_vt = view_trace_rect.collidepoint(mouse_pos)
            vt_bg = (
                (37, 99, 235)
                if (can_view and is_hover_vt)
                else ((59, 130, 246) if can_view else (226, 232, 240))
            )
            vt_fg = (255, 255, 255) if can_view else (100, 116, 139)
            pygame.draw.rect(screen, vt_bg, view_trace_rect, border_radius=5)
            pygame.draw.rect(screen, (148, 163, 184), view_trace_rect, 1, border_radius=5)
            vt_lbl = font.render("View Trace", True, vt_fg)
            screen.blit(
                vt_lbl,
                (
                    view_trace_rect.centerx - vt_lbl.get_width() // 2,
                    view_trace_rect.centery - vt_lbl.get_height() // 2,
                ),
            )

        # Gom mũi tên theo cặp (from, to) để không vẽ chồng cung/nhãn lên nhau
        grouped_arrows: dict[tuple[str, str], list[dict[str, str]]] = {}
        for ar in arrows:
            if ar["from"] not in nodes or ar["to"] not in nodes:
                continue
            grouped_arrows.setdefault((ar["from"], ar["to"]), []).append(ar)

        line_col = (71, 85, 105)

        for (src, dst), group in grouped_arrows.items():
            x1, y1 = nodes[src]
            x2, y2 = nodes[dst]
            combined_labels = [f"{a['read']}, {a['write']}, {a['move']}" for a in group]

            if src == dst:
                # Khuyên gắn sát mép trên node, chạy thuận chiều kim đồng hồ và mũi tên chạm viền node
                loop_r = 16
                loop_cx = x1
                loop_cy = y1 - node_radius - loop_r * 0.55

                arc_pts: list[tuple[float, float]] = []
                steps_arc = 28
                start_deg = 152.0
                end_deg = -28.0
                for s in range(steps_arc + 1):
                    ang = math.radians(start_deg + (end_deg - start_deg) * s / steps_arc)
                    px_a = loop_cx + math.cos(ang) * loop_r
                    py_a = loop_cy - math.sin(ang) * loop_r
                    arc_pts.append((px_a, py_a))

                if len(arc_pts) >= 2:
                    pygame.draw.lines(screen, line_col, False, arc_pts, 2)

                # Kéo điểm đầu mũi tên chạm sát viền trên node
                tip_x, tip_y = arc_pts[-1]
                tip_y = min(tip_y, y1 - node_radius + 1)
                ang_to_node = math.atan2(y1 - tip_y, x1 - tip_x)
                head_len = 9
                left_x = tip_x - head_len * math.cos(ang_to_node - 0.45)
                left_y = tip_y - head_len * math.sin(ang_to_node - 0.45)
                right_x = tip_x - head_len * math.cos(ang_to_node + 0.45)
                right_y = tip_y - head_len * math.sin(ang_to_node + 0.45)
                pygame.draw.polygon(
                    screen,
                    line_col,
                    [(tip_x, tip_y), (left_x, left_y), (right_x, right_y)],
                )

                # Xếp các dòng thông số lên trên đỉnh khuyên, cách nhau rõ ràng
                top_y = loop_cy - loop_r - 2
                for line_idx, text_item in enumerate(reversed(combined_labels)):
                    lbl = font.render(text_item, True, (15, 23, 42))
                    lbl_x = int(loop_cx - lbl.get_width() // 2)
                    lbl_y = int(top_y - (line_idx + 1) * (lbl.get_height() + 1))
                    screen.blit(lbl, (lbl_x, lbl_y))
            else:
                dx = x2 - x1
                dy = y2 - y1
                dist = math.hypot(dx, dy) or 1.0
                ux = dx / dist
                uy = dy / dist

                start_x = x1 + ux * node_radius
                start_y = y1 + uy * node_radius
                tip_x = x2 - ux * node_radius
                tip_y = y2 - uy * node_radius

                pygame.draw.line(screen, line_col, (start_x, start_y), (tip_x, tip_y), 2)

                angle = math.atan2(dy, dx)
                head_len = 10
                left_x = tip_x - head_len * math.cos(angle - 0.45)
                left_y = tip_y - head_len * math.sin(angle - 0.45)
                right_x = tip_x - head_len * math.cos(angle + 0.45)
                right_y = tip_y - head_len * math.sin(angle + 0.45)
                pygame.draw.polygon(
                    screen,
                    line_col,
                    [(tip_x, tip_y), (left_x, left_y), (right_x, right_y)],
                )

                nx_perp = -uy
                ny_perp = ux
                if ny_perp > 0:
                    nx_perp = -nx_perp
                    ny_perp = -ny_perp

                base_x = start_x + (tip_x - start_x) * 0.56
                base_y = start_y + (tip_y - start_y) * 0.56
                for idx_l, text_item in enumerate(combined_labels):
                    lbl = font.render(text_item, True, (15, 23, 42))
                    offset_dist = 13 + idx_l * (lbl.get_height() + 2)
                    anchor_x = base_x + nx_perp * offset_dist
                    anchor_y = base_y + ny_perp * offset_dist
                    lbl_x = int(anchor_x - lbl.get_width() // 2)
                    lbl_y = int(anchor_y - lbl.get_height() // 2)
                    screen.blit(lbl, (lbl_x, lbl_y))

        if current_tool == "arrow" and arrow_start is not None and arrow_start in nodes:
            sx, sy = nodes[arrow_start]
            pygame.draw.line(screen, (59, 130, 246), (sx, sy), mouse_pos, 2)

        # Vẽ các node
        start_state = tm_loaded.start if tm_loaded is not None else "q0"
        accept_states = (
            set(canvas_accept_states)
            if canvas_accept_states
            else (set(tm_loaded.accept) if tm_loaded is not None else set())
        )
        reject_states = set(tm_loaded.reject) if tm_loaded is not None else set()

        for name, (nx, ny) in nodes.items():
            cx, cy = int(nx), int(ny)

            if name == active_graph_state:
                fill_col = (254, 240, 138)
                border_col = (217, 119, 6)
                border_w = 4
            elif name == arrow_start:
                fill_col = (219, 234, 254)
                border_col = (30, 41, 59)
                border_w = 2
            elif name in accept_states:
                fill_col = (236, 253, 245)
                border_col = (5, 150, 105)
                border_w = 2
            elif name in reject_states:
                fill_col = (254, 242, 242)
                border_col = (220, 38, 38)
                border_w = 2
            else:
                fill_col = (255, 255, 255)
                border_col = (30, 41, 59)
                border_w = 2

            if name == start_state:
                tip_x = cx - node_radius - 2
                tail_x = tip_x - 26
                arrow_col = (37, 99, 235)
                pygame.draw.line(screen, arrow_col, (tail_x, cy), (tip_x, cy), 2)
                pygame.draw.polygon(
                    screen,
                    arrow_col,
                    [(tip_x, cy), (tip_x - 8, cy - 5), (tip_x - 8, cy + 5)],
                )

            pygame.draw.circle(screen, fill_col, (cx, cy), node_radius)
            pygame.draw.circle(screen, border_col, (cx, cy), node_radius, border_w)

            if name in accept_states or name in reject_states:
                pygame.draw.circle(screen, border_col, (cx, cy), max(4, node_radius - 5), 2)

            txt = font.render(name, True, (15, 23, 42))
            screen.blit(txt, (cx - txt.get_width() // 2, cy - txt.get_height() // 2))

        # Vẽ menu và thanh icon công cụ
        pygame.draw.rect(screen, (235, 238, 242), (0, 0, width, 34))
        pygame.draw.line(screen, (200, 205, 212), (0, 34), (width, 34), 1)
        for name, rect in top_items:
            is_open = active_menu == name
            pygame.draw.rect(
                screen,
                (205, 220, 245) if is_open else (235, 238, 242),
                rect,
                border_radius=4,
            )
            txt = font.render(name, True, (20, 20, 20))
            screen.blit(txt, (rect.x + 10, rect.y + 5))

        pygame.draw.rect(screen, (246, 248, 250), (0, 35, width, 42))
        pygame.draw.line(screen, (200, 205, 212), (0, 77), (width, 77), 1)

        hovered_tool_label: str | None = None
        for tool_id, label, rect in tools:
            selected = current_tool == tool_id
            if rect.collidepoint(mouse_pos):
                hovered_tool_label = label
            bg = (59, 130, 246) if selected else (226, 232, 240)
            fg = (255, 255, 255) if selected else (20, 20, 20)
            pygame.draw.rect(screen, bg, rect, border_radius=5)
            pygame.draw.rect(screen, (140, 150, 165), rect, 1, border_radius=5)
            _draw_tool_icon(screen, tool_id, rect, fg)

        if hovered_tool_label is not None:
            tip_surf = font.render(hovered_tool_label, True, (15, 23, 42))
            screen.blit(tip_surf, (286, 49))

        if pending_arrow is not None:
            pygame.draw.rect(
                screen, (255, 255, 255), (box_x, box_y, box_w, box_h), border_radius=6
            )
            pygame.draw.rect(
                screen, (51, 65, 85), (box_x, box_y, box_w, box_h), 2, border_radius=6
            )

            labels = [
                ("read", "Read:"),
                ("write", "Write:"),
                ("move", "Move (click):"),
            ]
            for key, text_lbl in labels:
                f_rect = field_rects[key]
                lbl_surf = font.render(text_lbl, True, (15, 23, 42))
                screen.blit(lbl_surf, (box_x + 14, f_rect.y + 6))

                is_act = active_field == key
                pygame.draw.rect(
                    screen,
                    (239, 246, 255) if is_act else (248, 250, 252),
                    f_rect,
                    border_radius=4,
                )
                pygame.draw.rect(
                    screen,
                    (37, 99, 235) if is_act else (148, 163, 184),
                    f_rect,
                    2 if is_act else 1,
                    border_radius=4,
                )
                val_surf = font.render(input_values[key], True, (15, 23, 42))
                screen.blit(
                    val_surf,
                    (
                        f_rect.centerx - val_surf.get_width() // 2
                        if key == "move"
                        else f_rect.x + 8,
                        f_rect.y + 7,
                    ),
                )

            pygame.draw.rect(screen, (34, 197, 94), ok_rect, border_radius=5)
            ok_txt = font.render("OK", True, (255, 255, 255))
            screen.blit(
                ok_txt,
                (
                    ok_rect.centerx - ok_txt.get_width() // 2,
                    ok_rect.centery - ok_txt.get_height() // 2,
                ),
            )

            pygame.draw.rect(screen, (226, 232, 240), cancel_rect, border_radius=5)
            cancel_txt = font.render("Hủy", True, (30, 41, 59))
            screen.blit(
                cancel_txt,
                (
                    cancel_rect.centerx - cancel_txt.get_width() // 2,
                    cancel_rect.centery - cancel_txt.get_height() // 2,
                ),
            )

        active_word_display = get_active_word()
        info_str = (
            f"Input: {active_word_display}"
            if (single_input is not None or batch_mode)
            else "Input: (chưa nhập)"
        )
        info_surf = font.render(info_str, True, (51, 65, 85))
        screen.blit(info_surf, (width - info_surf.get_width() - 16, 48))

        if active_menu == "Input":
            pygame.draw.rect(screen, (255, 255, 255), (76, 32, 145, 56))
            pygame.draw.rect(screen, (148, 163, 184), (76, 32, 145, 56), 1)
            for _, label, sub_rect in input_menu_items:
                pygame.draw.rect(screen, (248, 250, 252), sub_rect)
                txt = font.render(label, True, (20, 20, 20))
                screen.blit(txt, (sub_rect.x + 10, sub_rect.y + 7))

        if input_dialog_open:
            pygame.draw.rect(
                screen, (255, 255, 255), (in_box_x, in_box_y, in_box_w, in_box_h), border_radius=6
            )
            pygame.draw.rect(
                screen, (51, 65, 85), (in_box_x, in_box_y, in_box_w, in_box_h), 2, border_radius=6
            )

            title_surf = font.render("Nhập chuỗi test (1 tình huống):", True, (15, 23, 42))
            screen.blit(title_surf, (in_box_x + 16, in_box_y + 16))

            pygame.draw.rect(screen, (239, 246, 255), in_field_rect, border_radius=4)
            pygame.draw.rect(screen, (37, 99, 235), in_field_rect, 2, border_radius=4)
            val_surf = font.render(single_input_draft, True, (15, 23, 42))
            screen.blit(val_surf, (in_field_rect.x + 8, in_field_rect.y + 8))

            pygame.draw.rect(screen, (34, 197, 94), in_ok_rect, border_radius=5)
            ok_txt = font.render("OK", True, (255, 255, 255))
            screen.blit(
                ok_txt,
                (
                    in_ok_rect.centerx - ok_txt.get_width() // 2,
                    in_ok_rect.centery - ok_txt.get_height() // 2,
                ),
            )

            pygame.draw.rect(screen, (226, 232, 240), in_cancel_rect, border_radius=5)
            cancel_txt = font.render("Hủy", True, (30, 41, 59))
            screen.blit(
                cancel_txt,
                (
                    in_cancel_rect.centerx - cancel_txt.get_width() // 2,
                    in_cancel_rect.centery - cancel_txt.get_height() // 2,
                ),
            )

        if active_menu == "File":
            pygame.draw.rect(screen, (255, 255, 255), (10, 32, 120, 56))
            pygame.draw.rect(screen, (148, 163, 184), (10, 32, 120, 56), 1)
            for _, label, sub_rect in file_menu_items:
                pygame.draw.rect(screen, (248, 250, 252), sub_rect)
                txt = font.render(label, True, (20, 20, 20))
                screen.blit(txt, (sub_rect.x + 10, sub_rect.y + 7))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()