from pathlib import Path

BASE = Path("configs").resolve()

def read_config(filename):
    target = (BASE / filename).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()
