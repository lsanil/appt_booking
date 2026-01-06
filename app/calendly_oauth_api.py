from pathlib import Path
from typing import Dict, Any
import json
import base64
import urllib.parse
import requests
import time


class CalendlyOAuthAPI:
    TOKEN_FILE_NAME = "calendly_auth_tokens.json"
    CREDS_FILE_NAME = "calendly_oauth_creds.json"

    DEFAULT_AUTHZ_ENDPOINT = "https://auth.calendly.com/oauth/authorize"
    DEFAULT_TOKEN_ENDPOINT = "https://auth.calendly.com/oauth/token"

    # Buffer time in seconds to refresh the token before it actually expires (5 minutes)
    EXPIRATION_BUFFER_SECONDS = 300

    def __init__(self, folder_path: str):
        self.folder_path: Path = Path(folder_path)
        self.creds_file_path: Path = self.folder_path.joinpath(self.CREDS_FILE_NAME)
        self.token_file_path: Path = self.folder_path.joinpath(self.TOKEN_FILE_NAME)
        self.token_data: Dict[str, Any] = {}

        self._load_credentials()
        self._load_token_data()

    def _load_credentials(self) -> None:
        """Loads and parses the credential file."""
        if not self.creds_file_path.is_file():
            raise FileNotFoundError(f"Credentials file not found: {self.creds_file_path}")

        data = json.loads(self.creds_file_path.read_text())

        self.client_id = data["client_id"]
        self.client_secret = data["client_secret"]
        self.redirect_uri = data["redirect_uri"]
        self.webhook_signing_key = data["webhook_signing_key"]
        self.authz_endpoint = data.get("authz_endpoint", self.DEFAULT_AUTHZ_ENDPOINT)
        self.token_endpoint = data.get("token_endpoint", self.DEFAULT_TOKEN_ENDPOINT)

    def _load_token_data(self) -> None:
        """Loads existing token data if the file exists."""
        if self.token_file_path.is_file() and self.token_file_path.exists():
            try:
                self.token_data = json.loads(self.token_file_path.read_text())
            except json.JSONDecodeError:
                self.token_data = {}

    def get_authorize_uri(self) -> str:
        """Constructs the full authorization URL."""
        params = {
            "client_id": self.client_id,
            "response_type": "code",
            "redirect_uri": self.redirect_uri
        }
        query_string = urllib.parse.urlencode(params)
        return f"{self.authz_endpoint}?{query_string}"

    def is_authorized(self) -> bool:
        # Checks if a valid access token exists in memory
        # Assume that if token data exists, then the organization has authorized meta to create appointments
        return "access_token" in self.token_data

    def fetch_access_token_from_code(self, oauth_code: str) -> None:
        """Exchanges an authorization code for an access token."""
        if not oauth_code or not oauth_code.strip():
            raise ValueError("oauth_code cannot be empty")

        payload = {
            "grant_type": "authorization_code",
            "code": oauth_code,
            "redirect_uri": self.redirect_uri
        }

        self._request_oauth_token(payload)

    def fetch_api_auth_token(self, force_fetch: bool = False) -> str:
        self._load_access_token_from_refresh_token(force_fetch)
        return self.token_data['access_token']

    def get_token_owner_canonical_id(self) -> str:
        if not self.is_authorized():
            raise RuntimeError("Not authorized, access token required")
        return self.token_data["owner"]

    def get_token_organization_canonical_id(self) -> str:
        if not self.is_authorized():
            raise RuntimeError("Not authorized, access token required")
        return self.token_data["organization"]

    def get_creds_and_token_data(self) -> Dict[str, Any]:
        if not self.is_authorized():
            raise RuntimeError("Not authorized, access token required")

        creds_data: Dict[str, Any] = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_uri,
            "webbook_signing_key": self.webhook_signing_key,
            "authz_endpoint": self.authz_endpoint,
            "token_endpoint": self.token_endpoint
        }

        ret = {"token_data": self.token_data, "creds_data": creds_data}
        return ret

    def clear_token_data(self):
        if self.is_authorized():
            self.token_file_path.write_text("{}")
            self.token_data = {}

    def _load_access_token_from_refresh_token(self, force_fetch: bool = False):
        if not self.is_authorized():
            raise RuntimeError("Not authorized, get access token from code first")

        if not self._should_fetch_access_token(force_fetch):
            return None

        payload = {
            "grant_type": "refresh_token",
            "refresh_token": self.token_data['refresh_token']
        }

        self._request_oauth_token(payload)
        return None

    def _request_oauth_token(self, data: Dict[str, str]) -> None:
        """Common method to perform the token POST request."""
        headers = self._get_basic_auth_headers()
        response = requests.post(self.token_endpoint, headers=headers, data=data)
        self._handle_token_response(response)

    def _get_basic_auth_headers(self, content_type: str = "application/x-www-form-urlencoded") -> Dict[str, str]:
        """Generates Basic Auth headers using Client ID and Secret."""
        credentials = f"{self.client_id}:{self.client_secret}"
        encoded_cred = base64.b64encode(credentials.encode("utf-8")).decode("utf-8")
        return {
            "Authorization": f"Basic {encoded_cred}",
            "Content-Type": content_type
        }

    def _handle_token_response(self, response: requests.Response) -> None:
        """Parses the response, updates inmemory state, and saves to file."""
        if response.status_code == 400:
            raise RuntimeError(f"Token request failed: {response.json()}")

        response.raise_for_status()

        self.token_data = response.json()
        self.token_file_path.write_text(json.dumps(self.token_data, indent=2))

    def _should_fetch_access_token(self, force_fetch: bool) -> bool:
        """Determines if the token is expired or about to expire."""
        if force_fetch:
            return True

        created_at = int(self.token_data.get("created_at", 0))
        expires_in = int(self.token_data.get("expires_in", 0))
        unix_expires = created_at + expires_in

        unix_now = int(time.time())

        # Force a refresh if the token is within the buffer window or expired
        return unix_now + self.EXPIRATION_BUFFER_SECONDS > unix_expires
