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

## Chạy test

- test nhanh

```bash
uv run pytest
```

- In ra chi tiết

```bash
uv run --with pytest pytest -v -s
```

## Chạy giao diện chính

```bash
uv run be
```

`uv sync` tự tạo môi trường ảo `.venv`; không cần kích hoạt thủ công.
