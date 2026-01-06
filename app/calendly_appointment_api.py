from dataclasses import dataclass
from datetime import datetime, timedelta, tzinfo
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo

import requests
from calendly_oauth_api import CalendlyOAuthAPI


@dataclass
class CalendlyEventLocationConfig:
    kind: str | None = None
    location: str | None = None
    additional_info: str | None = None
    phone_number: str | None = None


@dataclass
class CalendlyEventType:
    description: str | None = None
    uri: str | None = None
    name: str | None = None
    active: bool | None = None
    slug: str | None = None
    duration_minutes: int | None = None
    kind: str | None = None
    scheduling_url: str | None = None
    pooling_type: str | None = None
    type: str | None = None
    location_config: list[CalendlyEventLocationConfig] | None = None
    # location_config: list[CalendlyEventLocationConfig] | None = field(default_factory=list)
    # location_config: Optional[list[CalendlyEventLocationConfig]] = field(default_factory=list)
    # location_config: list[CalendlyEventLocationConfig] = field(default_factory=list)

@dataclass
class CalendlyPaginationInfo:
    next_page_token: str | None = None
    prev_page_token: str | None = None
    next_page_url: str | None = None
    prev_page_url: str | None = None
    # next_page_token: str | None = field(default_factory=str)
    # prev_page_token: str | None = field(default_factory=str)
    # next_page_url: str | None = field(default_factory=str)
    # prev_page_url: str | None

@dataclass
class CalendlyEventTypesResponse:
    event_types: Optional[list[CalendlyEventType]] = None
    pagination_info: CalendlyPaginationInfo | None = None
    response_dict: Optional[dict[str, Any]] = None
    # event_types: list[CalendlyEventType] = field(default_factory=list)
    # response_dict: dict[str, Any] = field(default_factory=dict)


@dataclass
class CalendlyAvailabilitySlot:
    start_time: str | None = None
    end_time: str | None = None
    # start_time: datetime = field(default_factory=datetime.now)
    # end_time: datetime = field(default_factory=datetime.now) or end_time: datetime | None = field(default_factory=datetime.now)
    scheduling_url: str | None = None
    invitees_remaining: int | None = None
    status: str | None = None


@dataclass
class CalendlyEventTypeAvailabilityResponse:
    slots: Optional[list[CalendlyAvailabilitySlot]] = None
    event_type_uri: str | None = None
    response_dict: Optional[dict[str, Any]] = None
    # response_dict: dict[str, Any] = field(default_factory=dict)
    # slots: Optional[list[CalendlyAvailabilitySlot]] = field(default_factory=list)


@dataclass
class CalendlyEventLocation:
    kind: str | None = None
    location: str | None = None


@dataclass
class CalendlyEventInvitee:
    name: str | None = None
    first_name: str | None = None
    last_name: str | None = None
    email: str = ""
    timezone: str = ""
    text_reminder_number: str | None = None

    def __post_init__(self):
        self.email = self._validate_email(self.email)
        self.name, self.first_name, self.last_name = self._validate_names(
            self.name, self.first_name, self.last_name
        )
        self.text_reminder_number = (
            self.text_reminder_number.strip() if self.text_reminder_number else ""
        )
        self._validate_timezone(self.timezone)

    @classmethod
    def _validate_email(cls, email: str) -> str:
        if not email or not email.strip() or "@" not in email:
            raise ValueError("Email address is required and must be valid")
        return email.strip()

    @classmethod
    def _validate_names(
        cls, name: str, first_name: str, last_name: str
    ) -> tuple[str, str, str]:
        clean_name = name.strip() if name else ""
        clean_first = first_name.strip() if first_name else ""
        clean_last = last_name.strip() if last_name else ""

        if not clean_name and not clean_first:
            raise ValueError("Name or first name is required")

        return clean_name, clean_first, clean_last

    @classmethod
    def _validate_timezone(cls, timezone: str) -> None:
        ZoneInfo(timezone)


@dataclass
class CalendlyScheduledEvent:
    event_name: str | None = None
    scheduled_event_uri: str | None = None
    cancel_url: str | None = None
    reschedule_url: str | None = None
    event_status: str | None = None
    event_created_at: datetime | None = None
    event_updated_at: datetime | None = None
    scheduling_method: str | None = None
    invitee_scheduled_by_uri: str | None = None
    invitee: CalendlyEventInvitee | None = None
    response_dict: dict[str, Any] | None = None
    # response_dict: Optional[dict[str, Any]]  = None
    # invitee: Optional[CalendlyEventInvitee] = None
    # response_dict: dict[str, Any] = field(default_factory=dict)
    # response_dict: dict[str, Any] | None = field(default_factory=dict)


class CalendlyAppointmentAPI:
    """API for interacting with the Calendly API"""

    BASE_URL = "https://api.calendly.com"
    ENDPOINT_EVENT_TYPES = f"{BASE_URL}/event_types"
    ENDPOINT_AVAILABLE_TIMES = f"{BASE_URL}/event_type_available_times"
    ENDPOINT_INVITEES = f"{BASE_URL}/invitees"

    def __init__(self, oauth_api: CalendlyOAuthAPI) -> None:
        #if not oauth_api.is_authorized():
            #raise RuntimeError("Not authorized, get access token from code first")
        self._oauth_api: CalendlyOAuthAPI = oauth_api

    def get_owner_id(self) -> str:
        return self._oauth_api.get_token_owner_canonical_id()

    def get_organization_id(self) -> str:
        return self._oauth_api.get_token_organization_canonical_id()

    def fetch_token_owner_event_types(self, count: int = 10, page_token: str = None) -> CalendlyEventTypesResponse:
        """
        Retrieves a list of event types owned by the token's user from the Calendly API. The event
        types are returned in descending order of their last update time.
        """

        query_params = {
            "user": self.get_owner_id(),
            "count": count,
            "sort": "updated_at:desc",
        }
        self._add_optional_fields(query_params, {"page_token": page_token})
        response_dict = self._make_get_request(self.ENDPOINT_EVENT_TYPES, query_params)

        resp_event_types: list[CalendlyEventType] = []
        for event_type in response_dict["collection"]:
            mapped_event_type = self._map_event_type(event_type)
            resp_event_types.append(mapped_event_type)

        api_response = CalendlyEventTypesResponse(event_types=resp_event_types, response_dict=response_dict)
        if response_dict.get("pagination"):
            api_response.pagination_info = CalendlyPaginationInfo()
            api_response.pagination_info.next_page_token = self.get_str_or_none(response_dict["pagination"], "next_page_token")
            api_response.pagination_info.prev_page_token = self.get_str_or_none(response_dict["pagination"], "previous_page_token")
            api_response.pagination_info.next_page_url = self.get_str_or_none(response_dict["pagination"], "next_page_url")
            api_response.pagination_info.prev_page_url = self.get_str_or_none(response_dict["pagination"], "previous_page_url")
        return api_response

    def fetch_event_type_availability_slots(self, event_type_uri: str, event_duration_mins: int, start_time: datetime, end_time: datetime) -> CalendlyEventTypeAvailabilityResponse:
        """
        Retrieves a list of availability slots for a given event type and time range from the Calendly API.
        The availability slots are returned in ascending order of their start time.
        """

        query_params = {
            "event_type": event_type_uri,
            "start_time": self._convert_local_datetime_to_utc_str(start_time),
            "end_time": self._convert_local_datetime_to_utc_str(end_time),
        }

        response_dict = self._make_get_request(self.ENDPOINT_AVAILABLE_TIMES, query_params)

        resp_slots: list[CalendlyAvailabilitySlot] = []
        for slot in response_dict["collection"]:
            mapped_slot = self._map_availability_slot(slot, start_time.tzinfo, event_duration_mins)
            resp_slots.append(mapped_slot)

        api_response = CalendlyEventTypeAvailabilityResponse(slots=resp_slots, event_type_uri=event_type_uri, response_dict=response_dict)
        return api_response

    def create_scheduled_event(self, event_type_uri: str, start_time: datetime, invitee: CalendlyEventInvitee, location: CalendlyEventLocation) -> CalendlyScheduledEvent:
        """
        Creates a scheduled event for a given event type, start time, invitee, and location using the Calendly API.
        The scheduled event is returned as a CalendlyScheduledEvent object.
        """

        post_data = {
            "event_type": event_type_uri,
            "start_time": CalendlyAppointmentAPI._convert_local_datetime_to_utc_str(start_time),
            "invitee": {
                "email": invitee.email,
                "timezone": invitee.timezone,
            },
            "location": {
                "kind": location.kind,
            }
        }

        self._add_optional_fields(post_data["invitee"], {
            "text_reminder_number": invitee.text_reminder_number,
            "name": invitee.name,
            "first_name": invitee.first_name,
            "last_name": invitee.last_name,
        })

        self._add_optional_fields(post_data["location"], {
            "location": location.location,
        })

        response_dict = self._make_post_request(self.ENDPOINT_INVITEES, post_data)
        scheduled_event = self._map_scheduled_event(response_dict, start_time.tzinfo, invitee)
        return scheduled_event

    def _make_api_headers(self, force_fetch_token: bool = False, content_type: str = "application/json") -> Dict[str, str]:
        access_token = self._oauth_api.fetch_api_auth_token(force_fetch_token)
        return {"Authorization": f"Bearer {access_token}", "Content-Type": content_type}

    def _make_get_request(self, url: str, params: Dict[str, Any], force_fetch_token: bool = False, content_type: str = "application/json") -> Dict[str, Any]:
        headers = self._make_api_headers(force_fetch_token, content_type)
        response = requests.get(url, headers=headers, params=params)
        if response.status_code == 400:
            raise RuntimeError(f"Token request failed: {response.json()}")
        response.raise_for_status()
        return response.json()

    def _make_post_request(self, url: str, data: Dict[str, Any], force_fetch_token: bool = False, content_type: str = "application/json") -> Dict[str, Any]:
        headers = self._make_api_headers(force_fetch_token, content_type)
        if content_type == "application/json":
            response = requests.post(url, headers=headers, json=data)
        else:
            response = requests.post(url, headers=headers, data=data)
        if response.status_code == 400:
            raise RuntimeError(f"Token request failed: {response.json()}")
        response.raise_for_status()
        return response.json()

    @staticmethod
    def get_str_or_none(data: Dict[str, Any], key: str) -> str | None:
        if key in data and data[key]:
            return data[key]
        return None

    @staticmethod
    def get_int_or_none(data: Dict[str, Any], key: str) -> int | None:
        if key in data and data[key] is not None:
            return int(data[key])
        return None

    @staticmethod
    def get_bool_or_none(data: Dict[str, Any], key: str) -> bool | None:
        if key in data and data[key] is not None:
            return bool(data[key])
        return None

    @staticmethod
    def _add_optional_fields(target: dict, fields: dict) -> None:
        target.update({k: v for k, v in fields.items() if v})

    @staticmethod
    def _convert_local_datetime_to_utc_str(local_datetime: datetime) -> str:
        if local_datetime.tzinfo is None:
            raise RuntimeError("Local datetime must have timezone info")
        utc_str = (
            local_datetime.astimezone(ZoneInfo("UTC"))
            .isoformat()
            .replace("+00:00", "Z")
        )
        return utc_str

    @staticmethod
    def _convert_utc_str_to_local_datetime(utc_str: str, tzi: tzinfo) -> datetime:
        # Python 3.11 supports parsing iso date time strings ending with Z
        return datetime.fromisoformat(utc_str).astimezone(tzi)

    @staticmethod
    def _map_event_type(data: Dict[str, Any]) -> CalendlyEventType:
        location_config: Optional[list[CalendlyEventLocationConfig]] = None
        if data.get("locations"):
            location_config = []
            for loc_config in data["locations"]:
                kind = loc_config.get("kind")
                cfg = CalendlyEventLocationConfig(kind=kind)
                cfg.location = CalendlyAppointmentAPI.get_str_or_none(loc_config, "location")
                cfg.additional_info = CalendlyAppointmentAPI.get_str_or_none(loc_config, "additional_info")
                cfg.phone_number = CalendlyAppointmentAPI.get_str_or_none(loc_config, "phone_number")
                location_config.append(cfg)

        return CalendlyEventType(
            name=CalendlyAppointmentAPI.get_str_or_none(data, "name"),
            uri=CalendlyAppointmentAPI.get_str_or_none(data, "uri"),
            description=CalendlyAppointmentAPI.get_str_or_none(data, "description_plain"),
            duration_minutes=CalendlyAppointmentAPI.get_int_or_none(data, "duration"),
            kind=CalendlyAppointmentAPI.get_str_or_none(data, "kind"),
            scheduling_url=CalendlyAppointmentAPI.get_str_or_none(data, "scheduling_url"),
            pooling_type=CalendlyAppointmentAPI.get_str_or_none(data, "pooling_type"),
            active=CalendlyAppointmentAPI.get_bool_or_none(data, "active"),
            slug=CalendlyAppointmentAPI.get_str_or_none(data, "slug"),
            type=CalendlyAppointmentAPI.get_str_or_none(data, "type"),
            location_config=location_config,
        )

    @staticmethod
    def _map_availability_slot(data: Dict[str, Any], tz_info: Optional[tzinfo], duration_mins: int) -> CalendlyAvailabilitySlot:
        start_dt = CalendlyAppointmentAPI._convert_utc_str_to_local_datetime(data["start_time"], tz_info)
        return CalendlyAvailabilitySlot(
            start_time=start_dt.isoformat(),
            end_time=(start_dt + timedelta(minutes=duration_mins)).isoformat(),
            scheduling_url=CalendlyAppointmentAPI.get_str_or_none(data, "scheduling_url"),
            status=CalendlyAppointmentAPI.get_str_or_none(data, "status"),
            invitees_remaining=CalendlyAppointmentAPI.get_int_or_none(data, "invitees_remaining"),
        )

    @staticmethod
    def _map_scheduled_event(data: Dict[str, Any], tz_info: Optional[tzinfo], invitee: CalendlyEventInvitee) -> CalendlyScheduledEvent:
        invitee_obj = CalendlyEventInvitee(
            name=invitee.name,
            first_name=invitee.first_name,
            last_name=invitee.last_name,
            email=invitee.email,
            timezone=invitee.timezone,
            text_reminder_number=invitee.text_reminder_number,
        )

        return CalendlyScheduledEvent(
            scheduled_event_uri=CalendlyAppointmentAPI.get_str_or_none(data, "event"),
            event_name=CalendlyAppointmentAPI.get_str_or_none(data, "name"),
            event_status=CalendlyAppointmentAPI.get_str_or_none(data, "status"),
            event_created_at=CalendlyAppointmentAPI._convert_utc_str_to_local_datetime(data["created_at"], tz_info),
            event_updated_at=CalendlyAppointmentAPI._convert_utc_str_to_local_datetime(data["updated_at"], tz_info),
            cancel_url=CalendlyAppointmentAPI.get_str_or_none(data, "cancel_url"),
            reschedule_url=CalendlyAppointmentAPI.get_str_or_none(data, "reschedule_url"),
            invitee_scheduled_by_uri=CalendlyAppointmentAPI.get_str_or_none(data, "invitee_scheduled_by"),
            scheduling_method=CalendlyAppointmentAPI.get_str_or_none(data, "scheduling_method"),
            invitee=invitee_obj,
            response_dict=data,
        )
