import json
from pathlib import Path
from typing import Any

from .model import TMDefinition
from .tape import BLANK


def tm_to_dict(
    tm: TMDefinition,
    positions: dict[str, tuple[float, float] | list[float]] | None = None,
) -> dict[str, Any]:
    """Chuyển TMDefinition (và tùy chọn tọa độ UI) thành dict thuần để serialize JSON."""
    delta_list = [
        {
            "state": state,
            "symbol": symbol,
            "next_state": t.next_state,
            "write": t.write,
            "move": t.move,
        }
        for state, symbol, t in tm.transitions()
    ]

    payload: dict[str, Any] = {
        "name": tm.name,
        "states": sorted(tm.states),
        "input_alphabet": sorted(tm.input_alphabet),
        "tape_alphabet": sorted(tm.tape_alphabet),
        "start": tm.start,
        "accept": sorted(tm.accept),
        "reject": sorted(tm.reject),
        "blank": tm.blank,
        "delta": delta_list,
    }

    if positions is not None:
        payload["positions"] = {
            state: [float(coords[0]), float(coords[1])]
            for state, coords in positions.items()
            if state in tm.states and len(coords) >= 2
        }

    return payload


def tm_from_dict(data: dict[str, Any]) -> tuple[TMDefinition, dict[str, tuple[float, float]]]:
    """Dựng lại TMDefinition từ dict JSON (tự chạy validate trong TMDefinition)."""
    if not isinstance(data, dict):
        raise ValueError("Dữ liệu JSON phải là một object (dict).")

    required_keys = ["states", "input_alphabet", "tape_alphabet", "start", "accept", "delta"]
    missing = [k for k in required_keys if k not in data]
    if missing:
        raise ValueError(f"Thiếu các trường bắt buộc trong JSON: {', '.join(missing)}")

    raw_delta = data["delta"]
    if not isinstance(raw_delta, list):
        raise ValueError("Trường 'delta' phải là một danh sách (list) các luật chuyển.")

    delta: dict[tuple[str, str], tuple[str, str, str]] = {}
    for idx, item in enumerate(raw_delta):
        if not isinstance(item, dict):
            raise ValueError(f"Phần tử delta[{idx}] không phải object hợp lệ.")
        for field in ("state", "symbol", "next_state", "write", "move"):
            if field not in item:
                raise ValueError(f"Phần tử delta[{idx}] thiếu trường {field!r}.")
        key = (item["state"], item["symbol"])
        if key in delta:
            raise ValueError(f"Trùng luật chuyển cho cặp {key!r}.")
        delta[key] = (item["next_state"], item["write"], item["move"])

    tm = TMDefinition(
        name=data.get("name", ""),
        states=data["states"],
        input_alphabet=data["input_alphabet"],
        tape_alphabet=data["tape_alphabet"],
        start=data["start"],
        accept=data["accept"],
        delta=delta,
        blank=data.get("blank", BLANK),
        reject=data.get("reject", []),
    )

    positions: dict[str, tuple[float, float]] = {}
    raw_pos = data.get("positions")
    if isinstance(raw_pos, dict):
        for state, coords in raw_pos.items():
            if state in tm.states and isinstance(coords, (list, tuple)) and len(coords) >= 2:
                positions[state] = (float(coords[0]), float(coords[1]))

    return tm, positions


def save_tm_json(
    tm: TMDefinition,
    file_path: str | Path,
    positions: dict[str, tuple[float, float] | list[float]] | None = None,
) -> Path:
    """Lưu TMDefinition ra file JSON (UTF-8, dễ đọc)."""
    path = Path(file_path)
    if path.suffix.lower() != ".json":
        path = path.with_suffix(".json")
    path.parent.mkdir(parents=True, exist_ok=True)

    payload = tm_to_dict(tm, positions=positions)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    return path


def load_tm_json(file_path: str | Path) -> tuple[TMDefinition, dict[str, tuple[float, float]]]:
    """Nạp file JSON và trả về (TMDefinition, positions)."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file JSON: {path}")

    with path.open("r", encoding="utf-8") as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            raise ValueError(f"File JSON không đúng định dạng: {e}") from e

    return tm_from_dict(data)