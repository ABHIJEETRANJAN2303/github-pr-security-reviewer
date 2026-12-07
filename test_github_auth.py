from app.github_auth import generate_jwt, load_github_config

app_client_id, _, private_key_path = load_github_config()

token = generate_jwt(app_client_id, private_key_path)

print("JWT generated successfully!")
print("Token type:", type(token).__name__)
print("Token length:", len(token))