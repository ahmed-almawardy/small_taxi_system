from functools import singledispatch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from uuid import uuid4

import jwt.exceptions
from datetime import datetime
from django.conf import settings

from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.request import Request


class JWTTokenUserAuthentication(BaseAuthentication):
    www_authenticate_realm = "api"
    auth_model = get_user_model()
    TOKEN_TYPE_PREFIX = "bearer"

    def authenticate_header(self, request: Request):
        return "Bearer %s" % self.www_authenticate_realm

    def authenticate(self, request: Request):
        auth_header = request.headers.get("Authorization")
        if not auth_header:
            return
        prefix, token = auth_header.split()
        if prefix.lower() != self.TOKEN_TYPE_PREFIX:
            raise AuthenticationFailed("Invalid Token Type")
        try:
            payload = jwt_token_decode(token)
        except jwt.exceptions.ExpiredSignatureError:
            raise AuthenticationFailed("Token expired")
        except jwt.exceptions.InvalidTokenError as e:
            print(f"{e=}")
            raise AuthenticationFailed("Token is invalid")
        except jwt.exceptions.PyJWTError as e:
            print(e)
            raise AuthenticationFailed("cann't authenticate request")

        user = self.get_user(payload["id"])

        return (user, payload)

    def get_user(self, user_id: str):
        user = self.auth_model.objects.filter(id=user_id).first()
        if not user:
            raise AuthenticationFailed("User not Found")
        return user


def jwt_token_decode(token):
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY,
        issuer=settings.JWT_ISS,
        audience=settings.JWT_AUD,
        algorithms=settings.JWT_ALGO,
    )


def jwt_access_token_payload():
    now = datetime.now()
    return dict(
        iat=now,
        type="access",
        jti=str(uuid4()),
        exp=now + settings.JWT_EXP,
        aud=settings.JWT_AUD,
        iss=settings.JWT_ISS,
    )


def jwt_refresh_token_payload():
    now = datetime.now()
    return dict(
        iat=now,
        type="refresh",
        jti=str(uuid4()),
        exp=now + settings.JWT_REFRESH_EXP,
        aud=settings.JWT_AUD,
        iss=settings.JWT_ISS,
    )


def jwt_generate_token(payload, token_type="access"):
    if token_type == "access":
        payload.update(jwt_access_token_payload())
    elif token_type == "refresh":
        payload.update(jwt_refresh_token_payload())
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGO)


@singledispatch
def jwt_invalidate_token(token: str | dict):
    print("process_jwt_decode was called")
    return _decode_token_str(
        token
    )  # default case, considering token is passed as string


@jwt_invalidate_token.register(str)
def _decode_token_str(token: str):
    token_dict = jwt_token_decode(token)
    timeout = (
        datetime.fromtimestamp(token_dict["exp"]) - datetime.now()
    ).seconds + 1  # 1 for covering the microseconds
    jti = token_dict["jti"]
    cache.set(jti, "blocked", timeout=timeout)


@jwt_invalidate_token.register(dict)
def _decode_token_dict(token: dict):
    timeout = (
        datetime.fromtimestamp(token["exp"]) - datetime.now()
    ).seconds + 1  # 1 for covering the microseconds
    jti = token["jti"]
    cache.set(jti, "blocked", timeout=timeout)


def is_jwt_blocked(token):
    # token_dict = jwt_token_decode(token)
    blocked = cache.get(token["jti"])
    return blocked and blocked == "blocked"
