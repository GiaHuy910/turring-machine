# machine chỉ để thêm máy thử, không có ý nghĩa báo cáo
from .model import TMDefinition
from .tape import BLANK

ANBNCN = TMDefinition(
    name="a^n b^n c^n",
    states={"q0", "q1", "q2", "q3", "q4", "qacc"},
    input_alphabet={"a", "b", "c"},
    tape_alphabet={"a", "b", "c", "X", "Y", "Z", BLANK},
    start="q0",
    accept={"qacc"},
    delta={
        ("q0", "a"): ("q1", "X", "R"),       # đánh dấu a
        ("q0", "Y"): ("q4", "Y", "R"),       # hết a -> kiểm tra phần còn lại
        ("q0", BLANK): ("qacc", BLANK, "S"),  # chuỗi rỗng
        ("q1", "a"): ("q1", "a", "R"),
        ("q1", "Y"): ("q1", "Y", "R"),
        ("q1", "b"): ("q2", "Y", "R"),       # đánh dấu b
        ("q2", "b"): ("q2", "b", "R"),
        ("q2", "Z"): ("q2", "Z", "R"),
        ("q2", "c"): ("q3", "Z", "L"),       # đánh dấu c
        ("q3", "a"): ("q3", "a", "L"),
        ("q3", "b"): ("q3", "b", "L"),
        ("q3", "Y"): ("q3", "Y", "L"),
        ("q3", "Z"): ("q3", "Z", "L"),
        ("q3", "X"): ("q0", "X", "R"),       # về tới X -> lượt mới
        ("q4", "Y"): ("q4", "Y", "R"),
        ("q4", "Z"): ("q4", "Z", "R"),
        ("q4", BLANK): ("qacc", BLANK, "S"),
    },
)
