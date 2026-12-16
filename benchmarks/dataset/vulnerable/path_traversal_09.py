def read_attachment(name):
    path = "attachments/" + name
    return open(path, "rb").read()  # VULNERABLE
