import pytest
from rest_framework.test import APIClient
from core.authentication import jwt_generate_token
from core.models import User, Client


@pytest.fixture
def user():
    return User.objects.create_user(email="test@user.com", username="testuser")


@pytest.fixture
def user_client():
    user = Client.objects.create_user_client(email="test@user_client.com")
    Client.objects.create(user=user, phone='01234')
    return user



@pytest.fixture
def user_dict(user):
    return {
        "id": user.id,
        "email": user.email,
    }


@pytest.fixture
def user_client_dict(user_client):
    return {
        "id": user_client.id,
        "email": user_client.email,
    }



@pytest.fixture
def user_token(user_dict):
    return jwt_generate_token(user_dict)



@pytest.fixture
def client_token(user_client_dict):
    return jwt_generate_token(user_client_dict)



@pytest.fixture
def api_as_user(user_token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {user_token}")
    return client


@pytest.fixture
def api_as_client(client_token):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {client_token}")
    return client


