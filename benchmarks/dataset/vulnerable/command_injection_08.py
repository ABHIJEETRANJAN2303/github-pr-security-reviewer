import os

def grep_file(pattern):
    return os.popen("grep " + pattern + " data.txt").read()  # VULNERABLE
