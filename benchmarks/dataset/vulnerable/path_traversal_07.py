from pathlib import Path

def load_template(template_name):
    target = Path("templates") / template_name
    return target.read_text()  # VULNERABLE
