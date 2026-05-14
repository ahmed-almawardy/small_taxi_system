from datetime import datetime

from django.db.transaction import atomic
from django_email_validators import validate_email_non_disposable, validate_email_mx
from rest_framework import serializers
from django.contrib.auth import get_user_model
from rest_framework.exceptions import ValidationError

from core.authentication import jwt_generate_token
from core.models import Client, User
from drf_spectacular.extensions import OpenApiAuthenticationExtension

from core.services import (
    verify_user_otp,
    CanNotVerifyException,
    send_email_verification,
)


class UserNotClientException(ValidationError):
    default_detail = "this user has no client account"


class UserNotActiveException(ValidationError):
    default_detail = "this user is not activated"


class ClientJWTPayloadSerializer(serializers.ModelSerializer):
    client_id = serializers.CharField(source="id")
    email = serializers.StringRelatedField(source="user.email", read_only=True)
    id = serializers.StringRelatedField(source="user.id")
    first_name = serializers.StringRelatedField(source="user.first_name")
    last_name = serializers.StringRelatedField(source="user.last_name")
    username = serializers.StringRelatedField(source="user.username")

    class Meta:
        model = Client
        fields = [
            "id",
            "client_id",
            "username",
            "email",
            "phone",
            "first_name",
            "last_name",
        ]


class JWTAuthenticationScheme(OpenApiAuthenticationExtension):
    target_class = "core.authentication.JWTTokenUserAuthentication"
    name = "JWTAuth"  #  Swagger UI

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
        }


class ClientLoginSerializer(serializers.Serializer):
    email = serializers.EmailField(
        write_only=True,
    )
    access_token = serializers.CharField(read_only=True)

    default_error_messages = {
        "invalid_email": "this email is invalid",
        "not_found": "no user was found",
    }

    def validate_email(self, email):
        user = get_user_model().objects.filter(email=email).first()
        if not hasattr(user, "client"):
            raise UserNotClientException
        if not user.is_active:
            raise UserNotActiveException

        serializer = ClientJWTPayloadSerializer(instance=user.client)
        token = jwt_generate_token(serializer.data)
        self.context["access_token"] = token  #  context is for arbitrary data
        user.last_login = datetime.now()
        user.save()
        return email

    def validate(self, attrs):
        attrs["access_token"] = self.context["access_token"]

        return attrs


class ResendCodeVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField(
        validators=[validate_email_non_disposable, validate_email_mx], write_only=True
    )
    status = serializers.BooleanField(read_only=True)

    def validate_email(self, value):
        instance = get_user_model().objects.filter(email=value).first()
        if not instance:
            raise ValidationError(detail="user not found")
        self.instance: User = instance
        return value

    @atomic
    def save(self, **kwargs):
        email = self.validated_data["email"]
        send_email_verification(email)  # send code
        self.instance.is_active = False
        self.instance.save()  # deactivate user until he enters the otp token
        self.validated_data["status"] = True
        self.instance = None  # to pass validated_data into the to_representation method
        return {"status": True}


class VerifyCodeSerializer(serializers.Serializer):
    otp = serializers.CharField(min_length=6, max_length=6, write_only=True)
    status = serializers.BooleanField(read_only=True)

    def validate(self, attrs):
        try:
            user, verified = verify_user_otp(otp=attrs["otp"])
            user.is_active = True
            user.save()
        except CanNotVerifyException as e:
            raise ValidationError({"otp": e.args[0]})

        attrs["status"] = (
            verified  # will be passed to to_representation, because there is no instance
        )
        return attrs

    def save(self, **kwargs):
        return self.validated_data
