from pathlib import Path

BASE = Path("/uploads").resolve()

def download_file(name):
    target = (BASE / name).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_bytes()
