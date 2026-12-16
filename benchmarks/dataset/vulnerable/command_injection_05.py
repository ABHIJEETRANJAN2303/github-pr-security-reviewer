import subprocess

def convert(filename):
    command = f"convert {filename} output.png"
    return subprocess.run(command, shell=True)  # VULNERABLE
