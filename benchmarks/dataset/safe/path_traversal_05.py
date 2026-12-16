from pathlib import Path

BASE = Path("static/images").resolve()

def serve_image(name):
    target = (BASE / name).resolve()
    if not target.is_relative_to(BASE):
        raise ValueError("Invalid path")
    return target.read_bytes()
