from pathlib import Path

BASE = Path("/srv/docs").resolve()

def load_document(name):
    target = (BASE / name).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_text()
