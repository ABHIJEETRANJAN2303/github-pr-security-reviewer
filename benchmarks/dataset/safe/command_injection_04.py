import subprocess

def check_file(filename):
    return subprocess.run(["file", filename], check=True, capture_output=True)
