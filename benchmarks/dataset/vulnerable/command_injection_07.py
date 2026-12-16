import subprocess

def traceroute(host):
    command = "traceroute " + host
    return subprocess.run(command, shell=True)  # VULNERABLE
