from django.db.models import Q
from itertools import chain

from datetime import datetime
from django.contrib.gis.geos import Point
from drf_spectacular.types import OpenApiTypes

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.request import Request
from rest_framework.decorators import action
from drf_spectacular.utils import extend_schema, extend_schema_view, OpenApiParameter

from .auth_serializers import ClientLoginSerializer, ResendCodeVerificationSerializer
from .authentication import (
    jwt_invalidate_token,
    jwt_generate_token,
)
from .clients import SearchBarExecutor
from events.producers import message_trip_driver
from .models import Client, User, TripRequest, TripStatus, TripOfferStatus, TripRequestOffer
from .permissions import (
    CanResendOTPToken,
    CanVerifyOTPToken,
    UserClientCanLogin,
    JWTTokenNotExpired,
    RequestUserActive,
    ClientCanCreateTrip,
)
from .serializers import (
    ClientSerializer,
    UserReadSerializer,
    ClientTripSerializer,
    TripRequestSerializer, AddressGeoJsonModelSerializer, AreaGeoJsonModelSerializer, TripOfferSerializer,
    TripRequestStatusSerializer,
)
from .auth_serializers import VerifyCodeSerializer

from rest_framework.response import Response
from rest_framework.viewsets import GenericViewSet
from rest_framework.mixins import ListModelMixin, UpdateModelMixin, DestroyModelMixin

from .services import trip_prepare_factory, after_offer_accepted, after_trip_status_changed


# TODO:
#  5- Add AI/LLM for customer support to work with rag [it may need a seperated service for Customer Support and tickets]


@extend_schema_view(
    list=extend_schema(tags=["client"]),
    update=extend_schema(tags=["client"]),
    destroy=extend_schema(tags=["client"]),
    partial_update=extend_schema(tags=["client"]),
    get_client_user=extend_schema(
        tags=["client"],
    ),
    get_email_code_resend=extend_schema(tags=["client"]),
    post_client_user_verify=extend_schema(tags=["client"]),
    trip_search=extend_schema(tags=["trip"]),
    get_trip_prepare=extend_schema(tags=["trip"]),
    get_current_pending_trips=extend_schema(tags=["trip"]),
    get_current_trips_offers=extend_schema(tags=["trip"]),
    patch_current_trip_offer=extend_schema(tags=["trip"]),
    put_current_trip=extend_schema(tags=["trip"]),
    get_address_search=extend_schema(
        tags=["trip"],
        parameters=[
            OpenApiParameter(
                name="address",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                description="Search address",
            ),
            OpenApiParameter(
                name="zoom",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                description="zoom level for the search result, it can be used to control the details of the search result, for example: zoom=18 will return more detailed result than zoom=10",
                default=18,
            )

        ],
    ),
    post_client_register=extend_schema(tags=["auth"]),
    post_client_login=extend_schema(tags=["auth"]),
    get_client_user_logout=extend_schema(tags=["auth"]),
    get_refresh_token=extend_schema(tags=["auth"]),
)
class ClientViewSet(
    GenericViewSet, ListModelMixin, UpdateModelMixin, DestroyModelMixin
):
    serializer_class = ClientSerializer
    queryset = Client.objects.all()
    permission_classes = [IsAuthenticated, JWTTokenNotExpired, RequestUserActive]

    def paginate_queryset(self, queryset):
        # forcing pagination (could be done by Nginx)
        request: Request = self.request
        if self.paginator.limit_query_param not in request.query_params:
            request.query_params._mutable = True
            request.query_params[self.paginator.limit_query_param] = (
                self.paginator.default_limit
            )
            request.query_params._mutable = False
        return super().paginate_queryset(queryset)

    @action(
        ["POST"],
        detail=False,
        url_path="register",
        url_name="register",
        description="Client creating new account",
        authentication_classes=[],
        permission_classes=[AllowAny],
    )
    def post_client_register(
        self, request: Request, version: str, *args, **kwargs
    ) -> Response:
        serializer = ClientSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(
        methods=["POST"],
        name="trip-search",
        url_name="trip-search",
        url_path="trip-search",
        description="Client creating new trip request",
        detail=False,
        # serializer_class=,
        permission_classes=permission_classes + [ClientCanCreateTrip],
    )
    def trip_create(self, request: Request, version: str, *args, **kwargs):
        serializer = ClientTripSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @action(
        methods=["POST"],
        url_path="trip-prepare",
        url_name="trip-prepare",
        detail=False,
        serializer_class=TripRequestSerializer,
        permission_classes=[IsAuthenticated, JWTTokenNotExpired],
    )
    def get_trip_prepare(
        self, request: Request, version: str, *args, **kwargs
    ) -> Response:
        response_data = trip_prepare_factory(request)
        message_trip_driver(response_data)
        return Response(data=response_data)

    @action(
        detail=False,
        methods=['GET'],
        url_path='pending-trips',
        url_name='pending-trips',
        serializer_class=TripRequestSerializer,
    )
    def get_current_pending_trips(self, request: Request, version: str, *args, **kwargs) -> Response:
        client = request.user.client
        qs = TripRequest.objects.pending(client=client)
        serializer = TripRequestSerializer(instance=qs, many=True, context={'request': request})
        return Response(data=serializer.data, status=200)


    @action(
        detail=False,
        methods=['GET'],
        url_path=r'trip/(?P<id>\d+)/offers',
        url_name='trip-offers',
        serializer_class=TripOfferSerializer,
    )
    def get_current_trips_offers(self, request: Request, id: int, version: str, *args, **kwargs) -> Response:
        client = request.user.client
        qs = TripRequest.objects.offers(client=client, id=id)
        serializer = TripOfferSerializer(instance=qs, many=True, context={'request': request})
        return Response(data=serializer.data, status=200)


    @action(
        detail=False,
        methods=['PUT'],
        url_path=r'trip/(?P<id>\d+)/offer-replay/(?P<offer_id>\d+)',
        url_name='trip-offer-replay',
        serializer_class=TripOfferSerializer,
    )
    def patch_current_trip_offer(
            self, request: Request, id: int, offer_id:int, version: str, *args, **kwargs) -> Response:
        client = request.user.client
        offer = TripRequest.objects.offers(client=client, id=id).filter(id=offer_id)
        if not offer:
            return Response(data={'offer': "Not Found"}, status=404)
        offer = offer.get()
        serializer = TripOfferSerializer(data=request.data, instance=offer,context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        after_offer_accepted(offer_id, id)
        return Response(data=serializer.data, status=200)

    @action(
        detail=False,
        methods=['PUT'],
        url_path=r'trip/(?P<id>\d+)',
        url_name='trip-start',
        serializer_class=TripRequestStatusSerializer,
    )
    def put_current_trip(self, request: Request, id: int, version: str) -> Response:
        client = request.user.client
        offers = TripRequest.objects.offers(client=client, id=id, status=TripOfferStatus.ACCEPTED)
        offers_count = offers.count()
        if offers_count > 1:
            offer = offers.last()
            offers.exclude(id=offer.id).update(status=TripOfferStatus.REJECTED)
        trip = TripRequest.objects.filter(
            ~Q(status=TripStatus.DONE),
            id=id
        ).first()
        if not trip:
            return Response({'trip': 'Not Found'}, status=404)
        serializer = TripRequestStatusSerializer(data=request.data, instance=trip,context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        if not serializer.context.get('already_sent', True):
            after_trip_status_changed(id, serializer.validated_data['status'])
        return Response(data=serializer.data, status=200)



    @action(
        methods=["POST"],
        detail=False,
        authentication_classes=[],
        permission_classes=[UserClientCanLogin],
        serializer_class=ClientLoginSerializer,
        url_path="login",
        url_name="login",
    )
    def post_client_login(self, request, version, *args, **kwargs):
        serializer = ClientLoginSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data, status=200)

    @action(
        methods=["GET"],
        detail=False,
        url_path="user",
        url_name="client-user",
        serializer_class=UserReadSerializer,
    )
    def get_client_user(
        self, request: Request, version: str, *args, **kwargs
    ) -> Response:
        user = self.request.user
        data = UserReadSerializer(instance=user).data
        return Response(data=data)

    @action(
        methods=["POST"],
        detail=False,
        url_name="resend-code-verification",
        url_path="resend-code-verification",
        serializer_class=ResendCodeVerificationSerializer,
        authentication_classes=[],
        permission_classes=[CanResendOTPToken],
    )
    def get_email_code_resend(
        self, request: Request, version: str, *args, **kwargs
    ) -> Response:
        serializer: ResendCodeVerificationSerializer = ResendCodeVerificationSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(data=serializer.data, status=status.HTTP_200_OK)

    @action(
        methods=["POST"],
        detail=False,
        url_name="code-verify",
        url_path="code-verify",
        serializer_class=VerifyCodeSerializer,
        authentication_classes=[],
        permission_classes=[CanVerifyOTPToken],
    )
    def post_client_user_verify(self, request: Request, version: str, *args, **kwargs):
        serializer: VerifyCodeSerializer = VerifyCodeSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(data=serializer.data, status=200)

    @action(
        methods=["GET"],
        detail=False,
        description="log out",
        url_path="logout",
        url_name="logout",
        permission_classes=[IsAuthenticated],
    )
    def get_client_user_logout(
        self, request: Request, version: str, *args, **kwargs
    ) -> Response:
        user: User = request.user
        jwt_invalidate_token(request.auth)
        user.last_login = datetime.now()
        user.save()
        return Response(data={"status": True})

    @action(
        methods=["GET"],
        detail=False,
        description="refresh token",
        url_path="token-refresh",
        url_name="token-refresh",
        permission_classes=[IsAuthenticated, JWTTokenNotExpired],
    )
    def get_refresh_token(
        self, request: Request, version: str, *args, **kwargs
    ) -> Response:
        jwt_invalidate_token(request.auth)
        refresh_token = jwt_generate_token(request.auth, token_type="refresh")
        return Response(data={"refresh": refresh_token})

    @action(
        methods=["GET"],
        url_name="address-search",
        url_path="address-search",
        detail=False,
        description="Finding address writing by user",
    )
    def get_address_search(
        self, request: Request, version: str, *args, **kwargs
    ) -> Response:
        if (
            "address" not in request.query_params
            or request.query_params["address"].strip() == ""
        ):
            raise ValidationError(
                {
                    "address": "you must pass ?address as query parameter in the GET request url"
                }
            )
        zoom = request.query_params.get("zoom", 18)
        executor = SearchBarExecutor()
        data = executor.search(request.query_params["address"], zoom=zoom)
        return Response(data=data)
