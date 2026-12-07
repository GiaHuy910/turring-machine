# Turring Machine

## Yêu cầu

- Python 3.13 trở lên
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Git

## Bắt đầu

Clone dự án và đi vào thư mục:

```bash
git clone https://github.com/GiaHuy910/turring-machine.git
cd turring-machine
```

Cài các dependency theo `uv.lock`:

```bash
uv sync
```

Chạy dự án:

```bash
uv run be
```

`uv sync` tự tạo môi trường ảo `.venv`; không cần kích hoạt thủ công.

## Thêm dependency

Ví dụ thêm thư viện `requests`:

```bash
uv add requests
```

Thay `requests` bằng tên thư viện cần thêm. `uv add` sẽ cập nhật `pyproject.toml`, `uv.lock` và môi trường ảo.
