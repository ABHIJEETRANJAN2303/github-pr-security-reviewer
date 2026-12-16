import subprocess

def ping(host):
    command = "ping -c 1 " + host
    return subprocess.run(command, shell=True)  # VULNERABLE
