import re
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractUser, UserManager
from django.contrib.gis.geos import LineString
from django.core.exceptions import ValidationError
from django.db import models
from django.contrib.gis.db.models import (
    PointField,
    PolygonField,
    LineStringField,
)
from django.db.models import CheckConstraint, Q, QuerySet
from django.db.models.manager import Manager
from django.db.transaction import atomic
from moneyed.classes import Money
from phonenumber_field.modelfields import PhoneNumberField
from django_email_validators.validators import (
    validate_email_non_disposable,
    validate_email_mx,
)
from djmoney.models.fields import MoneyField



# from django.contrib.gis.measure import D  # Distance
# D()


class CustomUserManager(UserManager):
    def _extract_username(self, email):
        username = re.sub(r"/@|\.|\-|\!|#\|\$|%|\^|&|\*/\s", " ", email.split("@")[0])
        if not username:
            raise ValidationError(f"username is not valid {username}")
        return re.sub(r"/\s+/", " ", username).strip()

    def _create_user(self, username, email, password, **extra_fields):
        """
        Create and save a user with the given username, email, and password.
        """
        if not username:
            username = self._extract_username(email)
        user: User = self._create_user_object(username, email, password, **extra_fields)
        user.set_unusable_password()
        user.save(using=self._db)
        return user


class User(AbstractUser):
    email = models.EmailField(
        max_length=250,
        validators=[
            validate_email_non_disposable,
            validate_email_mx,
        ],
    )

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        swappable = "AUTH_USER_MODEL"
        ordering = ["is_active", "-last_login", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["email"], name="user_email_unique_idxcn")
        ]


class CustomClientManager(Manager):
    def create_user_client(self, **data):
        return get_user_model().objects.create_user(username=None, **data)


class Client(models.Model):
    class Meta:
        ordering = ["-id"]
        constraints = [
            CheckConstraint(
                condition=Q(rating__lte=settings.MAX_RATING),
                name="client_rating_lte_MAX_RATING",
            ),
            models.UniqueConstraint(
                fields=["phone"],
                name="unique_phone_idx",
            ),
        ]

    user = models.OneToOneField("User", related_name="client", on_delete=models.CASCADE)
    phone = PhoneNumberField()
    location = models.ForeignKey(
        "Location", null=True, blank=True, on_delete=models.DO_NOTHING
    )
    created_at = models.DateTimeField(auto_now=True)
    rating = models.IntegerField(default=0)

    objects = CustomClientManager()

    def __str__(self):
        return f"{self.user.username} ({self.user.email})"


class Area(models.Model):
    """Parent for Location or self-parent."""

    name = models.CharField(max_length=200)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE)
    geometry = PolygonField(geography=True, srid=4326, spatial_index=True) # as WGP84
    osm_value = models.CharField(max_length=100, null=True, blank=True)
    osm_type = models.CharField(max_length=100, null=True, blank=True)
    osm_id = models.IntegerField(null=True, blank=True)
    type = models.CharField(max_length=100, null=True, blank=True)
    category = models.CharField(max_length=100, null=True, blank=True)

    def __str__(self):
        return self.name


class Location(models.Model):
    """Point info"""

    name = models.CharField(max_length=200)
    type = models.CharField(null=True, blank=True)
    osm_id = models.BigIntegerField(null=True, blank=True)
    category = models.CharField(max_length=100, null=True, blank=True)
    display_name = models.CharField(max_length=250, null=True, blank=True)
    osm_value = models.CharField(max_length=100, null=True, blank=True)
    osm_type = models.CharField(max_length=100, null=True, blank=True)
    geometry = PointField(geography=True, srid=4326)
    area = models.ForeignKey(
        "Area",
        on_delete=models.CASCADE,
        related_name="locations",
        null=True,
        blank=True,
    )

    def __str__(self):
        return f"{self.name}"

    

class TripStatus(models.TextChoices):
    PROCESS  = "process"
    CREATED  = "created"
    PENDING  = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    STARTED  = "started"
    CANCELED = "canceled"
    DONE     = "done"

    @classmethod
    def get_start_finish_choices(cls):
        return (
            (cls.STARTED.value, cls.STARTED.label),
            (cls.CANCELED.value, cls.CANCELED.label),
            (cls.DONE.value, cls.DONE.label)
        )


class TripRequestQuerySet(QuerySet):
    def pending(self, client=None):
        qs = self.filter(status=TripStatus.PENDING, offers__isnull=False).distinct()
        if client is not None:
            qs = qs.filter(client=client)
        return qs


class TripRequestManager(Manager):
    @atomic
    def create_prepare(self, validated_data):
        from core.services import get_create_location

        routing_data = validated_data.pop("routing_data")
        location_from_area, location_to_area = validated_data.pop("areas").values()
        validated_data['location_from']['area'] = location_from_area
        validated_data['location_to']['area'] = location_to_area
        location_from = get_create_location(validated_data['location_from'])
        location_to   = get_create_location(validated_data['location_to'])
        triprequest = self.create(
            client=validated_data['client'],
            price=Money(routing_data["price"], "USD"),
            geometry=LineString(routing_data["geometry"]["coordinates"]),
            location_from=location_from,
            location_to=location_to,
        )
        return triprequest


    def get_queryset(self):
        return TripRequestQuerySet(self.model, using=self._db)

    def pending(self, client=None):
        return self.get_queryset().pending(client)

    def offers(self, id:int, client, status='pending'):
        qs =  self.pending(client=client).filter(id=id)
        if not qs:
            return qs.none()
        return qs.first().offers.filter(status=status)


class TripOfferStatus(models.TextChoices):
    PENDING  = 'pending'
    ACCEPTED = "accepted"
    REJECTED = "rejected"

    @classmethod
    def to_replay(cls):
        return tuple(
            choice for choice in cls.choices if choice[0] != cls.PENDING.value
        )


class TripRequestOffer(models.Model):
    driver_id = models.IntegerField()
    driver_vehicle_info = models.JSONField(null=True, blank=True)
    trip_request = models.ForeignKey(
        'TripRequest',
        related_name='offers',
        on_delete=models.CASCADE,
    )
    status=models.CharField(choices=TripOfferStatus.choices, default=TripOfferStatus.PENDING)


class TripRequest(models.Model):
    client = models.ForeignKey("Client", on_delete=models.CASCADE)
    location_from = models.ForeignKey(
        "Location", on_delete=models.CASCADE, related_name="trips_from"
    )
    location_to = models.ForeignKey(
        "Location", on_delete=models.CASCADE, related_name="trips_to"
    )
    status = models.CharField(
        max_length=20, choices=TripStatus.choices, default=TripStatus.PROCESS
    )
    price = MoneyField(
        max_digits=6,
        decimal_places=2,
        currency_choices=settings.DEFAULT_CURRENCY_CHOICES,
    )
    geometry = LineStringField( # route
        geography=True,
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TripRequestManager()

    def __str__(self):
        return f"{self.location_from} -> {self.location_to} {self.price} status: {self.status}"
