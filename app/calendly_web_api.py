from typing import Optional

from calendly_appointment_api import CalendlyAppointmentAPI, CalendlyEventType, CalendlyEventTypesResponse
from calendly_oauth_api import CalendlyOAuthAPI
from dataclasses import dataclass
import jsons
from pathlib import Path

@dataclass
class CalendlyRegisteredEventTypeInfo:
    event_type_uri: Optional[str]
    event_type: Optional[str]
    event_duration_in_mins: Optional[int]
    location_kind: Optional[str]
    location_value: Optional[str]

    @classmethod
    def from_json(cls, json_str: str):
        return jsons.loads(json_str, CalendlyRegisteredEventTypeInfo)
    def to_json(self) -> str:
        return jsons.dumps(self, indent=4)

class CalendlyWebAPI:

    REGISTERED_EVENT_INFO_FILE_NAME = "calendly_registered_event_info.json"

    def __init__(self, folder_path: str, oauth_api: CalendlyOAuthAPI, appointment_api: CalendlyAppointmentAPI):
        self.folder_path: Path = Path(folder_path)
        if not self.folder_path.is_dir() or not self.folder_path.exists():
            raise FileNotFoundError(f"Folder path {folder_path} does not exist")

        self.registered_event_info_file_path: Path = self.folder_path.joinpath(self.REGISTERED_EVENT_INFO_FILE_NAME)

        self._oauth_api: CalendlyOAuthAPI = oauth_api
        self._appointment_api: CalendlyAppointmentAPI = appointment_api
        self._event_type_cache: dict[str, CalendlyEventType] | None= None

    def get_authorize_uri(self) -> str:
        return self._oauth_api.get_authorize_uri()

    def fetch_access_token(self, oauth_code: str) -> None:
        self._oauth_api.fetch_access_token_from_code(oauth_code)

    def is_oauth_setup_done(self) -> bool:
        return self._oauth_api.is_authorized()

    def fetch_event_types(self, count: int = 10, page_token: str = None) -> CalendlyEventTypesResponse:
        resp: CalendlyEventTypesResponse = self._appointment_api.fetch_token_owner_event_types(count, page_token)
        self._event_type_cache = {}
        for event_type in resp.event_types:
            self._event_type_cache[event_type.uri] = event_type
        return resp

    def register_event_type_for_scheduling(self, event_type_uri: str, location_kind: str, location_value: str) -> None:
        if not self._event_type_cache:
           raise RuntimeError("Event type cache not initialized, load event types first")

        event_type = self._event_type_cache.get(event_type_uri)
        if not event_type:
            raise RuntimeError(f"Event type {event_type_uri} not found in cache")

        state = CalendlyRegisteredEventTypeInfo(
            event_type_uri=event_type_uri,
            event_type=event_type.name,
            event_duration_in_mins=event_type.duration_minutes,
            location_kind=location_kind,
            location_value=location_value)

        self.registered_event_info_file_path.write_text(state.to_json(), encoding="utf-8")

    def get_registered_event_type_info(self) -> CalendlyRegisteredEventTypeInfo | None:
        if not self.registered_event_info_file_path.is_file():
            return None
        temp: str = self.registered_event_info_file_path.read_text(encoding="utf-8")
        return CalendlyRegisteredEventTypeInfo.from_json(temp)







