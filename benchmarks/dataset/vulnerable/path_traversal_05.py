def serve_image(image_name):
    path = "/static/images/" + image_name
    return open(path, "rb").read()  # VULNERABLE
