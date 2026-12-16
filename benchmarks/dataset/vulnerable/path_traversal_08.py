def export_report(filename):
    path = "/reports/" + filename
    return open(path, "rb").read()  # VULNERABLE
