import subprocess

def traceroute(host):
    return subprocess.run(["traceroute", host], check=True)
