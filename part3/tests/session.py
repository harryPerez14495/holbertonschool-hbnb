"""Issue signed fixture credentials for authenticated endpoint tests."""
from flask_jwt_extended import create_access_token


def sign_in(client, user_id):
    """Attach a token for an existing test user to subsequent requests."""
    with client.application.app_context():
        user = client.application.extensions["hbnb_facade"].get_user(user_id)
        token = create_access_token(user.id, additional_claims={
            "is_admin": user.is_admin})
    client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + token


def admin_client(app):
    """Seed the trusted fixture directly, then log in through the API."""
    credentials = dict(email="fixture-admin@example.org", password="test-only")
    with app.app_context():
        app.extensions["hbnb_facade"].create_user(dict(
            credentials, first_name="Admin", last_name="Test", is_admin=True))
    client = app.test_client()
    login = client.post("/api/v1/auth/login", json=credentials)
    client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + login.json["access_token"]
    return client
