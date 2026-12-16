import subprocess

def convert(filename):
    return subprocess.run(["convert", filename, "output.png"], check=True)
