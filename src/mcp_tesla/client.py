"""Tesla Fleet API client implementation."""

import json
import logging
import os
import webbrowser
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx
from pydantic import BaseModel, Field

logger = logging.getLogger("mcp-tesla")

# Import command signer
try:
    from .signer import TeslaCommandSigner
    SIGNER_AVAILABLE = True
except Exception as e:
    logger.warning(f"Command signing not available: {e}")
    SIGNER_AVAILABLE = False


class TeslaCredentials(BaseModel):
    """Tesla OAuth credentials."""

    access_token: str
    refresh_token: str
    expires_at: datetime
    token_type: str = "Bearer"
    region: str = "na"  # North America by default


class TeslaAPIError(Exception):
    """Base exception for Tesla API errors."""

    pass


class TeslaAuthenticationError(TeslaAPIError):
    """Authentication related errors."""

    pass


class TeslaRateLimitError(TeslaAPIError):
    """Rate limit exceeded."""

    pass


class TeslaClient:
    """Client for Tesla Fleet API."""

    # Tesla Fleet API base URLs
    AUTH_URL = "https://fleet-auth.prd.vn.cloud.tesla.com/oauth2/v3"
    API_BASE_URL = "https://fleet-api.prd.eu.vn.cloud.tesla.com"

    def __init__(
        self,
        client_id: str | None = None,
        client_secret: str | None = None,
        redirect_uri: str | None = None,
    ):
        """Initialize Tesla client.

        Args:
            client_id: Tesla application client ID
            client_secret: Tesla application client secret
            redirect_uri: OAuth redirect URI
        """
        self.client_id = client_id or os.getenv("TESLA_CLIENT_ID")
        self.client_secret = client_secret or os.getenv("TESLA_CLIENT_SECRET")
        self.redirect_uri = redirect_uri or os.getenv("TESLA_REDIRECT_URI")
        
        if not self.redirect_uri:
            raise TeslaAuthenticationError(
                "TESLA_REDIRECT_URI must be set (e.g., http://localhost:8888/callback or https://tesla.kien.cc/callback)"
            )

        if not self.client_id or not self.client_secret:
            raise TeslaAuthenticationError(
                "TESLA_CLIENT_ID and TESLA_CLIENT_SECRET must be set"
            )

        self.credentials_path = Path.home() / ".tesla" / "credentials.json"
        self.credentials_path.parent.mkdir(parents=True, exist_ok=True)

        self.credentials: TeslaCredentials | None = None
        self._load_credentials()

        self.client = httpx.Client(timeout=30.0)
        
        # Initialize command signer if available
        self.signer = None
        if SIGNER_AVAILABLE:
            try:
                self.signer = TeslaCommandSigner()
                logger.info("Command signing enabled")
            except Exception as e:
                logger.warning(f"Could not initialize signer: {e}")

    def _load_credentials(self) -> None:
        """Load credentials from disk."""
        if self.credentials_path.exists():
            try:
                data = json.loads(self.credentials_path.read_text())
                data["expires_at"] = datetime.fromisoformat(data["expires_at"])
                self.credentials = TeslaCredentials(**data)
                logger.info("Loaded credentials from disk")
            except Exception as e:
                logger.warning(f"Failed to load credentials: {e}")
                self.credentials = None

    def _save_credentials(self) -> None:
        """Save credentials to disk."""
        if self.credentials:
            data = self.credentials.model_dump()
            data["expires_at"] = data["expires_at"].isoformat()
            self.credentials_path.write_text(json.dumps(data, indent=2))
            logger.info("Saved credentials to disk")

    def _is_token_expired(self) -> bool:
        """Check if access token is expired."""
        if not self.credentials:
            return True
        return datetime.now() >= self.credentials.expires_at - timedelta(minutes=5)

    def _refresh_access_token(self) -> None:
        """Refresh the access token using refresh token."""
        if not self.credentials:
            raise TeslaAuthenticationError("No credentials available")

        logger.info("Refreshing access token")
        response = self.client.post(
            f"{self.AUTH_URL}/token",
            data={
                "grant_type": "refresh_token",
                "client_id": self.client_id,
                "refresh_token": self.credentials.refresh_token,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

        if response.status_code != 200:
            raise TeslaAuthenticationError(f"Token refresh failed: {response.text}")

        token_data = response.json()
        self.credentials.access_token = token_data["access_token"]
        self.credentials.expires_at = datetime.now() + timedelta(
            seconds=token_data["expires_in"]
        )

        if "refresh_token" in token_data:
            self.credentials.refresh_token = token_data["refresh_token"]

        self._save_credentials()
        logger.info("Access token refreshed successfully")

    def login(self) -> dict[str, Any]:
        """Initiate OAuth 2.0 authentication flow.

        Returns:
            Dictionary with status and message
        """
        # Generate authorization URL
        auth_params = {
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": "openid offline_access vehicle_device_data vehicle_cmds vehicle_charging_cmds",
        }
        auth_url = f"{self.AUTH_URL}/authorize?{urlencode(auth_params)}"

        logger.info(f"Opening browser for authentication: {auth_url}")
        webbrowser.open(auth_url)

        # Start local server to receive callback
        auth_code = None

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                nonlocal auth_code
                parsed = urlparse(self.path)
                if parsed.path == "/callback":
                    params = parse_qs(parsed.query)
                    if "code" in params:
                        auth_code = params["code"][0]
                        self.send_response(200)
                        self.send_header("Content-type", "text/html")
                        self.end_headers()
                        self.wfile.write(
                            b"<html><body><h1>Authentication successful!</h1>"
                            b"<p>You can close this window now.</p></body></html>"
                        )
                    else:
                        self.send_response(400)
                        self.end_headers()
                        self.wfile.write(b"Authentication failed")

            def log_message(self, format, *args):
                pass  # Suppress logs

        # Parse port from redirect URI
        parsed_uri = urlparse(self.redirect_uri)
        port = parsed_uri.port
        
        # If no port specified, use 80 for http, 443 for https, or default to 8888
        if port is None:
            if parsed_uri.scheme == 'https':
                port = 443
            elif parsed_uri.scheme == 'http':
                port = 80
            else:
                port = 8888
        
        # For remote domains (not localhost), we need to listen on all interfaces
        # and use a different port that can be tunneled
        hostname = parsed_uri.hostname
        if hostname and hostname not in ['localhost', '127.0.0.1']:
            # Use a local port for tunnel/reverse proxy
            port = int(os.getenv('TESLA_CALLBACK_PORT', '8888'))
            logger.info(f"Remote domain detected: {hostname}")
            logger.info(f"Starting local server on port {port}")
            logger.info(f"Make sure {hostname} points to localhost:{port}")
            logger.info(f"Use: cloudflared tunnel or ngrok http {port} --hostname={hostname}")

        server = HTTPServer(("0.0.0.0", port), CallbackHandler)
        logger.info(f"Waiting for callback on port {port}...")

        # Handle one request
        server.handle_request()
        server.server_close()

        if not auth_code:
            return {"status": "error", "message": "Failed to receive authorization code"}

        # Exchange code for tokens
        logger.info("Exchanging authorization code for tokens")
        response = self.client.post(
            f"{self.AUTH_URL}/token",
            data={
                "grant_type": "authorization_code",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "code": auth_code,
                "redirect_uri": self.redirect_uri,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

        if response.status_code != 200:
            return {
                "status": "error",
                "message": f"Token exchange failed: {response.text}",
            }

        token_data = response.json()
        self.credentials = TeslaCredentials(
            access_token=token_data["access_token"],
            refresh_token=token_data["refresh_token"],
            expires_at=datetime.now() + timedelta(seconds=token_data["expires_in"]),
        )
        self._save_credentials()

        return {
            "status": "success",
            "message": "Successfully authenticated with Tesla Fleet API",
        }

    def check_auth(self) -> dict[str, Any]:
        """Check authentication status.

        Returns:
            Dictionary with authentication status
        """
        if not self.credentials:
            return {
                "authenticated": False,
                "message": "Not authenticated. Please use tesla_login() first.",
            }

        if self._is_token_expired():
            try:
                self._refresh_access_token()
            except Exception as e:
                return {"authenticated": False, "message": f"Token refresh failed: {e}"}

        return {
            "authenticated": True,
            "message": "Authenticated with Tesla Fleet API",
            "expires_at": self.credentials.expires_at.isoformat(),
        }

    def _ensure_authenticated(self) -> None:
        """Ensure we have valid credentials."""
        if not self.credentials:
            raise TeslaAuthenticationError("Not authenticated. Please use tesla_login() first.")

        if self._is_token_expired():
            self._refresh_access_token()

    def _api_request(
        self, method: str, endpoint: str, **kwargs: Any
    ) -> dict[str, Any]:
        """Make authenticated API request.

        Args:
            method: HTTP method
            endpoint: API endpoint
            **kwargs: Additional request parameters

        Returns:
            Response JSON

        Raises:
            TeslaAuthenticationError: If not authenticated
            TeslaRateLimitError: If rate limit exceeded
            TeslaAPIError: For other API errors
        """
        self._ensure_authenticated()

        headers = kwargs.pop("headers", {})
        headers["Authorization"] = f"Bearer {self.credentials.access_token}"

        url = f"{self.API_BASE_URL}{endpoint}"
        response = self.client.request(method, url, headers=headers, **kwargs)

        if response.status_code == 401:
            # Try refreshing token once
            logger.info("Received 401, refreshing token")
            self._refresh_access_token()
            headers["Authorization"] = f"Bearer {self.credentials.access_token}"
            response = self.client.request(method, url, headers=headers, **kwargs)

        if response.status_code == 429:
            raise TeslaRateLimitError("Rate limit exceeded. Please try again later.")

        if response.status_code >= 400:
            raise TeslaAPIError(
                f"API request failed: {response.status_code} - {response.text}"
            )

        return response.json()

    # ============================================================================
    # Vehicle Endpoints
    # ============================================================================

    def list_vehicles(self) -> list[dict[str, Any]]:
        """List all vehicles in the account.

        Returns:
            List of vehicles with basic info
        """
        response = self._api_request("GET", "/api/1/vehicles")
        return response.get("response", [])

    def get_vehicle_data(self, vehicle_id: str) -> dict[str, Any]:
        """Get complete vehicle data.

        Args:
            vehicle_id: Vehicle ID

        Returns:
            Complete vehicle data including charge, climate, drive, and vehicle state
        """
        response = self._api_request("GET", f"/api/1/vehicles/{vehicle_id}/vehicle_data")
        return response.get("response", {})

    def wake_vehicle(self, vehicle_id: str) -> dict[str, Any]:
        """Wake up the vehicle.

        Args:
            vehicle_id: Vehicle ID

        Returns:
            Wake status
        """
        response = self._api_request("POST", f"/api/1/vehicles/{vehicle_id}/wake_up")
        return response.get("response", {})

    def get_charge_state(self, vehicle_id: str) -> dict[str, Any]:
        """Get vehicle charge state.

        Args:
            vehicle_id: Vehicle ID

        Returns:
            Charge state data
        """
        data = self.get_vehicle_data(vehicle_id)
        return data.get("charge_state", {})

    def get_climate_state(self, vehicle_id: str) -> dict[str, Any]:
        """Get vehicle climate state.

        Args:
            vehicle_id: Vehicle ID

        Returns:
            Climate state data
        """
        data = self.get_vehicle_data(vehicle_id)
        return data.get("climate_state", {})

    def get_drive_state(self, vehicle_id: str) -> dict[str, Any]:
        """Get vehicle drive state (location, etc).

        Args:
            vehicle_id: Vehicle ID

        Returns:
            Drive state data
        """
        data = self.get_vehicle_data(vehicle_id)
        return data.get("drive_state", {})

    def get_vehicle_state(self, vehicle_id: str) -> dict[str, Any]:
        """Get vehicle state (doors, locks, etc).

        Args:
            vehicle_id: Vehicle ID

        Returns:
            Vehicle state data
        """
        data = self.get_vehicle_data(vehicle_id)
        return data.get("vehicle_state", {})

    # ============================================================================
    # Vehicle Commands
    # ============================================================================

    def _vehicle_command(self, vehicle_id: str, command: str, **params: Any) -> dict[str, Any]:
        """Execute a vehicle command.

        Args:
            vehicle_id: Vehicle ID
            command: Command name
            **params: Command parameters

        Returns:
            Command response
        """
        # If signer is available, sign the command
        if self.signer:
            signed = self.signer.sign_command(command, params if params else None)
            json_data = signed
        else:
            json_data = params if params else None
        
        response = self._api_request(
            "POST",
            f"/api/1/vehicles/{vehicle_id}/command/{command}",
            json=json_data,
        )
        return response

    def honk_horn(self, vehicle_id: str) -> dict[str, Any]:
        """Honk the horn."""
        return self._vehicle_command(vehicle_id, "honk_horn")

    def flash_lights(self, vehicle_id: str) -> dict[str, Any]:
        """Flash the lights."""
        return self._vehicle_command(vehicle_id, "flash_lights")

    def lock_doors(self, vehicle_id: str) -> dict[str, Any]:
        """Lock all doors."""
        return self._vehicle_command(vehicle_id, "door_lock")

    def unlock_doors(self, vehicle_id: str) -> dict[str, Any]:
        """Unlock all doors."""
        return self._vehicle_command(vehicle_id, "door_unlock")

    def start_climate(self, vehicle_id: str) -> dict[str, Any]:
        """Start climate control."""
        return self._vehicle_command(vehicle_id, "auto_conditioning_start")

    def stop_climate(self, vehicle_id: str) -> dict[str, Any]:
        """Stop climate control."""
        return self._vehicle_command(vehicle_id, "auto_conditioning_stop")

    def set_temperature(
        self, vehicle_id: str, driver_temp: float, passenger_temp: float | None = None
    ) -> dict[str, Any]:
        """Set cabin temperature.

        Args:
            vehicle_id: Vehicle ID
            driver_temp: Driver temperature in Celsius
            passenger_temp: Passenger temperature in Celsius (defaults to driver temp)
        """
        if passenger_temp is None:
            passenger_temp = driver_temp
        return self._vehicle_command(
            vehicle_id,
            "set_temps",
            driver_temp=driver_temp,
            passenger_temp=passenger_temp,
        )

    def open_trunk(self, vehicle_id: str) -> dict[str, Any]:
        """Open rear trunk."""
        return self._vehicle_command(vehicle_id, "actuate_trunk", which_trunk="rear")

    def open_frunk(self, vehicle_id: str) -> dict[str, Any]:
        """Open front trunk (frunk)."""
        return self._vehicle_command(vehicle_id, "actuate_trunk", which_trunk="front")

    def start_charging(self, vehicle_id: str) -> dict[str, Any]:
        """Start charging."""
        return self._vehicle_command(vehicle_id, "charge_start")

    def stop_charging(self, vehicle_id: str) -> dict[str, Any]:
        """Stop charging."""
        return self._vehicle_command(vehicle_id, "charge_stop")

    def set_charge_limit(self, vehicle_id: str, percent: int) -> dict[str, Any]:
        """Set charge limit.

        Args:
            vehicle_id: Vehicle ID
            percent: Charge limit percentage (50-100)
        """
        if not 50 <= percent <= 100:
            raise ValueError("Charge limit must be between 50 and 100")
        return self._vehicle_command(vehicle_id, "set_charge_limit", percent=percent)

    def open_charge_port(self, vehicle_id: str) -> dict[str, Any]:
        """Open charge port door."""
        return self._vehicle_command(vehicle_id, "charge_port_door_open")

    def close_charge_port(self, vehicle_id: str) -> dict[str, Any]:
        """Close charge port door."""
        return self._vehicle_command(vehicle_id, "charge_port_door_close")

    def remote_start_drive(self, vehicle_id: str) -> dict[str, Any]:
        """Enable keyless driving (must start within 2 minutes)."""
        return self._vehicle_command(vehicle_id, "remote_start_drive")

    def set_sentry_mode(self, vehicle_id: str, enabled: bool) -> dict[str, Any]:
        """Enable or disable Sentry Mode."""
        return self._vehicle_command(vehicle_id, "set_sentry_mode", on=enabled)

    def vent_windows(self, vehicle_id: str) -> dict[str, Any]:
        """Vent all windows."""
        return self._vehicle_command(vehicle_id, "window_control", command="vent")

    def close_windows(self, vehicle_id: str) -> dict[str, Any]:
        """Close all windows."""
        return self._vehicle_command(vehicle_id, "window_control", command="close")
