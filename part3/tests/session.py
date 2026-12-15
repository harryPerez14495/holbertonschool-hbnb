"""Issue signed fixture credentials for authenticated endpoint tests."""
from flask_jwt_extended import create_access_token


def sign_in(client, user_id):
    """Attach a token for an existing test user to subsequent requests."""
    with client.application.app_context():
        user = client.application.extensions["hbnb_facade"].get_user(user_id)
        token = create_access_token(user.id, additional_claims={
            "is_admin": user.is_admin})
    client.environ_base["HTTP_AUTHORIZATION"] = "Bearer " + token
