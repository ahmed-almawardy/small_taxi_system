import unfold.admin
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.models import Group

from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

from core.models import Location, Client, TripRequest, User, Area, TripRequestOffer
from leaflet.admin import LeafletGeoAdmin


class NoChangeDeleteMixinPermission:
    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class NoAddMixinPermission:
    def has_add_permission(self, request, obj):
        return False

class ReadOnlyMixinPermission(NoAddMixinPermission, NoChangeDeleteMixinPermission):...


class LocationInlineTabular(
    NoChangeDeleteMixinPermission,
    unfold.admin.TabularInline
):
    model = Area.locations.field.model
    extra = 0
    fields = [
        'name', 'type', 'osm_id', 'osm_type', 'category'
    ]
    per_page = 15
    collapsible= True
    hide_title= True
    tab= True
    ordering_field = 'id'
    hide_ordering_field = True



@admin.register(Area)
class AreaAdminModel(LeafletGeoAdmin, ModelAdmin):
    search_fields = ["name", "id", "osm_id", "category", "osm_value", "osm_type"]
    list_display = ["id", "name",  "osm_id", "category", "osm_value", "osm_type"]
    inlines = [
        LocationInlineTabular
    ]

@admin.register(Location)
class LocationAdminModel(LeafletGeoAdmin, ModelAdmin):
    search_fields = ["name", "id", "osm_id", "category", "osm_value", "osm_type"]
    list_display = ["id", "name", "geometry", "osm_id", "category", "osm_value", "osm_type"]


admin.site.unregister(Group)  # unlink old auto registration for auth.group


@admin.register(Group)
class GroupAdmin(
    BaseGroupAdmin, ModelAdmin
):  # apply it as unfold model admin with custom style
    pass


class UserDevicesInline(NoAddMixinPermission, unfold.admin.TabularInline):
    # read only
    model = User.emaildevice_set.field.model
    readonly_fields = [
        "email",
        "name",
        "confirmed",
        "last_used_at",
        "last_generated_timestamp",
        "throttling_failure_count",
        "valid_until",
    ]
    extra = 0
    exclude = ["token"]


@admin.register(User)
class UserAdminModel(BaseUserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    inlines = [UserDevicesInline]

    def has_delete_permission(self, request, obj=None):
        return False  # cannot manually delete user

    readonly_fields = [
        "is_staff",
        "is_superuser",
        "username",
        "date_joined",
        "last_login",
    ]


@admin.register(Client)
class ClientAdminModel(ModelAdmin):
    list_display = ["id", "user", "phone", "location", "created_at", "rating"]
    search_fields = ["user__username", "user__email", "phone"]
    autocomplete_fields = ["location"]
    list_filter = ["id", "user__email", "phone", "rating", "created_at"]
    readonly_fields = [
        "created_at",
        "user",
    ]


class TripOfferInline(
    ReadOnlyMixinPermission,
    unfold.admin.TabularInline
):
    model = TripRequestOffer
    extra = 0
    hide_title = True
    ordering_field = 'id'
    ordering = ['-driver_id']


@admin.register(TripRequest)
class TripRequestAdminModel(LeafletGeoAdmin, ModelAdmin):
    def has_add_permission(self, request, *args, **kwargs):
        return False

    list_fullwidth = True
    list_display = [
        '__str__',
        'status',
        'price',
        'client',
        'created_at',
        'updated_at',
        'id'
    ]

    search_fields = [
        'status',
        'client',
        'id',
    ]

    list_filter = [
        'status',
        'client',
        'created_at',
        'updated_at'
    ]

    ordering_field = 'id'
    list_per_page = 10
    ordering = ['-id']

    inlines = [
        TripOfferInline
    ]