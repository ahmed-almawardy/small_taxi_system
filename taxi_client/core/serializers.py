import math

from django.contrib.auth import get_user_model
from django.db.transaction import atomic


from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.validators import UniqueValidator

from phonenumber_field.serializerfields import PhoneNumberField

from django_email_validators.validators import (
    validate_email_non_disposable,
    validate_email_mx,
)
from rest_framework_gis.serializers import GeoFeatureModelSerializer

from .models import Client, User, TripRequest, Location, Area, TripRequestOffer, TripStatus, TripOfferStatus
from .services import send_email_verification, calculate_trip_price, get_create_location, before_trip_prepare
from rest_framework_gis.fields import GeometryField

from djmoney.contrib.django_rest_framework import MoneyField


class UserIpInjectorCharField(serializers.ReadOnlyField):
    def get_attribute(self, instance):
        return self.root.context["request"].user_ip


class ClientSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(source="user.first_name")
    last_name = serializers.CharField(source="user.last_name")

    email = serializers.EmailField(
        source="user.email",
        validators=[
            UniqueValidator(
                queryset=get_user_model().objects.all(),
                message="this email is already registered",
            ),
            validate_email_mx,
            validate_email_non_disposable,
        ],
    )
    phone = PhoneNumberField(
        validators=[
            UniqueValidator(
                queryset=Client.objects.all(), message="this phone already registered"
            )
        ]
    )
    user_ip = UserIpInjectorCharField()

    @atomic
    def create(self, validated_data):
        Client = self.Meta.model
        user = validated_data.pop("user")
        user: User = Client.objects.create_user_client(**user)
        client = Client.objects.create(user=user, **validated_data)
        send_email_verification(user.email)
        return client

    class Meta:
        fields = [
            "email",
            "phone",
            "first_name",
            "last_name",
            "location",
            "created_at",
            "rating",
            "user_ip",
        ]
        model = Client


class UserReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = get_user_model()
        fields = [
            "username",
            "first_name",
            "last_name",
            "is_staff",
            "email",
            "is_active",
            "date_joined",
            "last_login",
        ]


class ClientTripSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.user.username", read_only=True)
    client_email = serializers.CharField(source="client.user.email", read_only=True)
    client_phone = PhoneNumberField(source="client.phone", read_only=True)
    location_str = serializers.CharField(source="location", read_only=True)
    client_rating = serializers.IntegerField(
        min_value=1, max_value=5, source="client.rating", read_only=True
    )
    location_id = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())

    class Meta:
        model = TripRequest
        fields = [
            "id",
            "client_id",
            "client_name",
            "client_email",
            "client_phone",
            "client_rating",
            "location_id",
            "location_str",
            "price",
            "status",
        ]


class SearchGeoJsonAddressSerializer(serializers.Serializer):
    country = serializers.CharField()
    country_code = serializers.CharField()
    state = serializers.CharField(required=False)


class CustomBBoxField(GeometryField):
    def to_representation(self, value):
        print(f'{value=}')
        res = super().to_representation(value)
        print(f'{res=}')
        return res

    def get_attribute(self, instance):
        try:
            res = super().get_attribute(instance)
            return res
        except AttributeError as e:
            area =  getattr(instance, 'area', None)
            if area and area.geometry:
                return area.geometry
        return

class AddressGeoJsonModelSerializer(GeoFeatureModelSerializer):
    osm_id = serializers.BigIntegerField()
    geometry = GeometryField(remove_duplicates=True)
    bbox = CustomBBoxField(write_only=True)
    display_name = serializers.CharField()
    name = serializers.CharField(allow_null=True, allow_blank=True)
    category = serializers.CharField()
    type = serializers.CharField()
    addresstype = serializers.CharField(write_only=True, required=False)
    address = SearchGeoJsonAddressSerializer(write_only=True, required=False)

    class Meta:
        model = Location
        geo_field = "geometry"
        bbox_geo_field ='bbox'

        fields = [
            # 'id',
            "osm_id",
            'display_name',
            'addresstype',
            'name',
            'geometry',
            'category',
            'type',
            "address",
            "osm_value",
            "bbox",
            "osm_type",
        ]
        # read_only_fields = ['id',]
        # extra_kwargs = {
        #     'id': {'required': False}
        # }

class AreaGeoJsonModelSerializer(GeoFeatureModelSerializer):
    osm_id = serializers.IntegerField()
    geometry = GeometryField(remove_duplicates=True)
    bbox = GeometryField(write_only=True)
    # display_name = serializers.CharField()
    name = serializers.CharField()
    category = serializers.CharField()
    type = serializers.CharField()
    # addresstype = serializers.CharField()
    # address = SearchGeoJsonAddressSerializer()

    class Meta:
        model = Area
        geo_field = "geometry"
        bbox_geo_field = 'bbox'

        fields = [
            "osm_id",
            # 'display_name',
            # 'addresstype',
            'name',
            'geometry',
            'category',
            'type',
            # "address",
            "osm_value",
            "bbox",
            "osm_type",
            ]


class DurationField(serializers.FloatField):
    def to_representation(self, value):
        CONVERT_TO_MINTUES = 60
        return math.ceil(value / CONVERT_TO_MINTUES)


class OSRMRouteSerializer(serializers.Serializer):
    geometry = GeometryField(remove_duplicates=True)
    duration = DurationField()
    distance = serializers.FloatField()
    price = MoneyField(
        read_only=True, max_digits=6, decimal_places=2, coerce_to_string=True
    )

    def validate(self, attrs):
        validated_attrs = super().validate(attrs)
        distance_meters = validated_attrs["distance"]
        CONVERT_TO_KM = 1000
        distance_km = distance_meters / CONVERT_TO_KM
        duration_minutes: int = self.fields["duration"].to_representation(
            validated_attrs["duration"]
        )
        price = calculate_trip_price(
            distance_km=distance_km, duration_minutes=duration_minutes
        )
        validated_attrs["price"] = price
        return validated_attrs


class TripPrepareLocationSerializer(serializers.ModelSerializer):
    geometry = GeometryField(source="point")

    class Meta:
        model = Location
        fields = [
            "id",
            "name",
            "type",
            "osm_id",
            "osm_key",
            "osm_value",
            "osm_type",
            "geometry",
        ]
        read_only_fields = [
            "id",
        ]


class TripRequestSerializer(serializers.ModelSerializer):
    location_from = AddressGeoJsonModelSerializer()
    location_to = AddressGeoJsonModelSerializer()
    geometry = GeometryField(read_only=True)

    class Meta:
        model = TripRequest
        fields = [
            "id",
            "status",
            "client",
            "location_from",
            "location_to",
            "price",
            "price_currency",
            "geometry",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "client",
            "price",
            "price_currency",
            "status",
            "created_at",
            "updated_at",
        ]

    def create(
        self,
        validated_data,
    ):
        validated_data.update(client=self.context['request'].user.client)
        before_trip_prepare(validated_data['client'])
        return TripRequest.objects.create_prepare(validated_data)

    def to_representation(self, instance):
        res = super().to_representation(instance)
        return res



class TripOfferSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=TripOfferStatus.to_replay())

    def validate_status(self, incoming_status: str):
        print(f'{incoming_status=}')
        breakpoint()


    class Meta:
        model = TripRequestOffer
        fields = [
            'id',
            'driver_id',
            'driver_vehicle_info',
            'trip_request_id',
            'status'
        ]
        read_only_fields = [
            'id',
            'driver_id',
            'driver_vehicle_info',
            'trip_request_id',
        ]



class TripRequestStatusSerializer(serializers.ModelSerializer):
    status = serializers.ChoiceField(choices=TripStatus.get_start_finish_choices())
    default_error_messages = {
        'invalid-status': 'you cannot set this status right now!'
    }

    def validate_status(self, incoming_status: str):
        instance_status = self.instance.status
        match (incoming_status, instance_status):
            case (new_status, old_status) if new_status == old_status:
                self.context['already_sent'] = True
                return new_status
            case (TripStatus.CANCELED, before_cancel) if before_cancel not in [TripStatus.STARTED, TripStatus.DONE]:
                return incoming_status
            case (TripStatus.STARTED, before_start) if before_start == TripStatus.PENDING:
                return incoming_status
            case (TripStatus.DONE, before_done) if before_done == TripStatus.STARTED:
                return incoming_status
            case _:
                self.fail('invalid-status')


    class Meta:
        model = TripRequest
        fields = ['status']