"""MCP server implementation for Tesla Fleet API using FastMCP."""

import logging
from typing import Any

from fastmcp import FastMCP

from .client import TeslaAPIError, TeslaAuthenticationError, TeslaClient, TeslaRateLimitError

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mcp-tesla")

# Initialize FastMCP server
mcp = FastMCP("Tesla Fleet")

# Global client instance
_client: TeslaClient | None = None


def get_client() -> TeslaClient:
    """Get or create Tesla client instance."""
    global _client
    if _client is None:
        _client = TeslaClient()
    return _client


@mcp.tool()
def tesla_login() -> str:
    """Authenticate with Tesla Fleet API through browser OAuth 2.0 flow.

    This will open a browser window for you to log in to your Tesla account.

    Returns:
        Authentication status message
    """
    try:
        client = get_client()
        result = client.login()

        if result.get("status") == "success":
            return f"✅ {result['message']}"
        else:
            return f"❌ {result['message']}"
    except Exception as e:
        logger.exception("Error during login")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def check_auth() -> str:
    """Check current Tesla authentication status.

    Returns:
        Authentication status and token expiration
    """
    try:
        client = get_client()
        result = client.check_auth()

        if result.get("authenticated"):
            return (
                f"✅ Authenticated with Tesla Fleet API\n"
                f"Token expires: {result.get('expires_at')}"
            )
        else:
            return f"❌ Not authenticated: {result.get('message')}"
    except Exception as e:
        logger.exception("Error checking auth")
        return f"❌ Error: {str(e)}"


# ==============================================================================
# Vehicle Information Tools
# ==============================================================================


@mcp.tool()
def list_vehicles() -> str:
    """List all Tesla vehicles in your account.

    Returns:
        Formatted list of vehicles with IDs and basic info
    """
    try:
        client = get_client()
        vehicles = client.list_vehicles()

        if not vehicles:
            return "📋 No vehicles found in your account."

        output = [f"🚗 Your Tesla vehicles ({len(vehicles)}):\n"]
        for vehicle in vehicles:
            state = vehicle.get("state", "unknown")
            status_emoji = "🟢" if state == "online" else "🔴" if state == "asleep" else "⚪"

            output.append(
                f"{status_emoji} {vehicle.get('display_name', 'Unknown')}\n"
                f"   Model: {vehicle.get('vehicle_config', {}).get('car_type', 'N/A')}\n"
                f"   VIN: {vehicle.get('vin', 'N/A')}\n"
                f"   State: {state}\n"
                f"   ID: {vehicle.get('id')}\n"
            )

        return "\n".join(output)
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error listing vehicles")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def get_vehicle_data(vehicle_id: str) -> str:
    """Get complete data for a specific vehicle.

    Args:
        vehicle_id: Tesla vehicle ID (from list_vehicles)

    Returns:
        Formatted vehicle data including battery, location, and status
    """
    try:
        client = get_client()
        data = client.get_vehicle_data(vehicle_id)

        charge = data.get("charge_state", {})
        drive = data.get("drive_state", {})
        climate = data.get("climate_state", {})
        vehicle = data.get("vehicle_state", {})

        battery_level = charge.get("battery_level", 0)
        battery_range = charge.get("battery_range", 0)
        charging = charge.get("charging_state", "Unknown")

        output = [
            f"🚗 {data.get('display_name', 'Tesla')} - {data.get('state', 'unknown').upper()}\n",
            f"🔋 Battery: {battery_level}% ({battery_range:.1f} mi)",
            f"⚡ Charging: {charging}",
        ]

        if charge.get("charging_state") == "Charging":
            charge_rate = charge.get("charge_rate", 0)
            time_to_full = charge.get("time_to_full_charge", 0)
            output.append(f"   Rate: {charge_rate} mi/hr, {time_to_full:.1f}h to full")

        output.extend(
            [
                f"\n🌡️ Climate: {climate.get('inside_temp', 0):.1f}°C inside, "
                f"{climate.get('outside_temp', 0):.1f}°C outside",
                f"❄️ Climate control: {'ON' if climate.get('is_climate_on') else 'OFF'}",
                f"\n📍 Location: {drive.get('latitude', 0):.6f}, {drive.get('longitude', 0):.6f}",
                f"🛣️ Odometer: {vehicle.get('odometer', 0):.1f} mi",
                f"\n🚪 Doors: {'🔒 Locked' if vehicle.get('locked') else '🔓 Unlocked'}",
                f"🪟 Windows: {'Closed' if not vehicle.get('fd_window') and not vehicle.get('fp_window') else 'Open'}",
            ]
        )

        return "\n".join(output)
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error getting vehicle data")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def get_charge_state(vehicle_id: str) -> str:
    """Get battery and charging information for a vehicle.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Detailed charging and battery information
    """
    try:
        client = get_client()
        charge = client.get_charge_state(vehicle_id)

        battery_level = charge.get("battery_level", 0)
        battery_range = charge.get("battery_range", 0)
        charge_limit = charge.get("charge_limit_soc", 0)
        charging = charge.get("charging_state", "Unknown")

        output = [
            f"🔋 Battery Status\n",
            f"Level: {battery_level}% (Limit: {charge_limit}%)",
            f"Range: {battery_range:.1f} mi",
            f"Status: {charging}",
        ]

        if charging == "Charging":
            charge_rate = charge.get("charge_rate", 0)
            charge_amps = charge.get("charge_amps", 0)
            charge_volts = charge.get("charger_voltage", 0)
            time_to_full = charge.get("time_to_full_charge", 0)
            charge_power = charge.get("charger_power", 0)

            output.extend(
                [
                    f"\n⚡ Charging Details:",
                    f"Rate: {charge_rate} mi/hr ({charge_power} kW)",
                    f"Current: {charge_amps}A @ {charge_volts}V",
                    f"Time to full: {time_to_full:.1f} hours",
                ]
            )

        port_open = charge.get("charge_port_door_open", False)
        output.append(f"\n🔌 Charge port: {'Open' if port_open else 'Closed'}")

        return "\n".join(output)
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error getting charge state")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def get_climate_state(vehicle_id: str) -> str:
    """Get climate control information for a vehicle.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Climate control status and temperature information
    """
    try:
        client = get_client()
        climate = client.get_climate_state(vehicle_id)

        inside_temp = climate.get("inside_temp", 0)
        outside_temp = climate.get("outside_temp", 0)
        driver_temp = climate.get("driver_temp_setting", 0)
        passenger_temp = climate.get("passenger_temp_setting", 0)
        is_on = climate.get("is_climate_on", False)

        output = [
            f"🌡️ Climate Status\n",
            f"Inside: {inside_temp:.1f}°C",
            f"Outside: {outside_temp:.1f}°C",
            f"Climate: {'✅ ON' if is_on else '❌ OFF'}",
        ]

        if is_on:
            output.extend(
                [
                    f"\nTarget temperatures:",
                    f"Driver: {driver_temp:.1f}°C",
                    f"Passenger: {passenger_temp:.1f}°C",
                ]
            )

        seat_heater_left = climate.get("seat_heater_left", 0)
        seat_heater_right = climate.get("seat_heater_right", 0)
        if seat_heater_left or seat_heater_right:
            output.append(
                f"\n🔥 Seat heaters: Driver {seat_heater_left}/3, Passenger {seat_heater_right}/3"
            )

        return "\n".join(output)
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error getting climate state")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def get_drive_state(vehicle_id: str) -> str:
    """Get location and driving information for a vehicle.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Location, speed, and heading information
    """
    try:
        client = get_client()
        drive = client.get_drive_state(vehicle_id)

        lat = drive.get("latitude", 0)
        lon = drive.get("longitude", 0)
        speed = drive.get("speed")
        heading = drive.get("heading", 0)
        shift_state = drive.get("shift_state")

        output = [
            f"📍 Location & Drive State\n",
            f"Coordinates: {lat:.6f}, {lon:.6f}",
            f"Heading: {heading}°",
        ]

        if shift_state:
            output.append(f"Shift: {shift_state}")

        if speed is not None and speed > 0:
            output.append(f"Speed: {speed} mph")
        else:
            output.append("Status: Parked")

        return "\n".join(output)
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error getting drive state")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def get_vehicle_state(vehicle_id: str) -> str:
    """Get door locks, windows, trunk status for a vehicle.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Vehicle state information (locks, windows, etc)
    """
    try:
        client = get_client()
        state = client.get_vehicle_state(vehicle_id)

        locked = state.get("locked", False)
        odometer = state.get("odometer", 0)
        software = state.get("car_version", "Unknown")

        output = [
            f"🚗 Vehicle State\n",
            f"🚪 Doors: {'🔒 Locked' if locked else '🔓 Unlocked'}",
            f"🛣️ Odometer: {odometer:.1f} mi",
            f"💾 Software: {software}",
        ]

        # Window status
        fd_window = state.get("fd_window", 0)
        fp_window = state.get("fp_window", 0)
        rd_window = state.get("rd_window", 0)
        rp_window = state.get("rp_window", 0)
        any_open = any([fd_window, fp_window, rd_window, rp_window])

        output.append(f"🪟 Windows: {'Open' if any_open else 'Closed'}")

        # Trunk status
        ft = state.get("ft", 0)  # Front trunk
        rt = state.get("rt", 0)  # Rear trunk

        if ft or rt:
            trunks = []
            if ft:
                trunks.append("Frunk")
            if rt:
                trunks.append("Trunk")
            output.append(f"🚪 Open: {', '.join(trunks)}")

        # Sentry mode
        sentry = state.get("sentry_mode", False)
        output.append(f"👁️ Sentry Mode: {'ON' if sentry else 'OFF'}")

        return "\n".join(output)
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error getting vehicle state")
        return f"❌ Error: {str(e)}"


# ==============================================================================
# Vehicle Command Tools
# ==============================================================================


@mcp.tool()
def wake_vehicle(vehicle_id: str) -> str:
    """Wake up a sleeping vehicle.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Wake status message
    """
    try:
        client = get_client()
        result = client.wake_vehicle(vehicle_id)
        state = result.get("state", "unknown")

        if state == "online":
            return "✅ Vehicle is now online"
        else:
            return f"⏳ Waking vehicle... Current state: {state}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error waking vehicle")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def honk_horn(vehicle_id: str) -> str:
    """Honk the horn.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.honk_horn(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 📯 Horn honked!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error honking horn")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def flash_lights(vehicle_id: str) -> str:
    """Flash the headlights.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.flash_lights(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 💡 Lights flashed!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error flashing lights")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def lock_doors(vehicle_id: str) -> str:
    """Lock all doors.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.lock_doors(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 🔒 Doors locked!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error locking doors")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def unlock_doors(vehicle_id: str) -> str:
    """Unlock all doors.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.unlock_doors(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 🔓 Doors unlocked!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error unlocking doors")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def start_climate(vehicle_id: str) -> str:
    """Start climate control (HVAC).

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.start_climate(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ ❄️ Climate control started!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error starting climate")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def stop_climate(vehicle_id: str) -> str:
    """Stop climate control (HVAC).

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.stop_climate(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ Climate control stopped"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error stopping climate")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def set_temperature(
    vehicle_id: str, driver_temp: float, passenger_temp: float | None = None
) -> str:
    """Set cabin temperature.

    Args:
        vehicle_id: Tesla vehicle ID
        driver_temp: Driver temperature in Celsius
        passenger_temp: Passenger temperature in Celsius (optional, defaults to driver temp)

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.set_temperature(vehicle_id, driver_temp, passenger_temp)

        if result.get("response", {}).get("result"):
            passenger_temp = passenger_temp or driver_temp
            return f"✅ 🌡️ Temperature set to {driver_temp}°C (driver) / {passenger_temp}°C (passenger)"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error setting temperature")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def open_trunk(vehicle_id: str) -> str:
    """Open the rear trunk.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.open_trunk(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 🚪 Trunk opened!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error opening trunk")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def open_frunk(vehicle_id: str) -> str:
    """Open the front trunk (frunk).

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.open_frunk(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 🚪 Frunk opened!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error opening frunk")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def start_charging(vehicle_id: str) -> str:
    """Start charging the vehicle.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.start_charging(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ ⚡ Charging started!"
        else:
            reason = result.get("response", {}).get("reason", "Unknown error")
            return f"❌ Failed: {reason}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error starting charging")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def stop_charging(vehicle_id: str) -> str:
    """Stop charging the vehicle.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.stop_charging(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ Charging stopped"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error stopping charging")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def set_charge_limit(vehicle_id: str, percent: int) -> str:
    """Set the charging limit.

    Args:
        vehicle_id: Tesla vehicle ID
        percent: Charge limit percentage (50-100)

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.set_charge_limit(vehicle_id, percent)

        if result.get("response", {}).get("result"):
            return f"✅ 🔋 Charge limit set to {percent}%"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except ValueError as e:
        return f"❌ {str(e)}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error setting charge limit")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def open_charge_port(vehicle_id: str) -> str:
    """Open the charge port door.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.open_charge_port(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 🔌 Charge port opened!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error opening charge port")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def close_charge_port(vehicle_id: str) -> str:
    """Close the charge port door.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.close_charge_port(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ Charge port closed"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error closing charge port")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def set_sentry_mode(vehicle_id: str, enabled: bool) -> str:
    """Enable or disable Sentry Mode.

    Args:
        vehicle_id: Tesla vehicle ID
        enabled: True to enable, False to disable

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.set_sentry_mode(vehicle_id, enabled)

        if result.get("response", {}).get("result"):
            status = "enabled" if enabled else "disabled"
            return f"✅ 👁️ Sentry Mode {status}"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error setting sentry mode")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def vent_windows(vehicle_id: str) -> str:
    """Vent all windows.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.vent_windows(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 🪟 Windows vented!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error venting windows")
        return f"❌ Error: {str(e)}"


@mcp.tool()
def close_windows(vehicle_id: str) -> str:
    """Close all windows.

    Args:
        vehicle_id: Tesla vehicle ID

    Returns:
        Command result
    """
    try:
        client = get_client()
        result = client.close_windows(vehicle_id)

        if result.get("response", {}).get("result"):
            return "✅ 🪟 Windows closed!"
        else:
            return f"❌ Failed: {result.get('response', {}).get('reason', 'Unknown error')}"
    except TeslaAuthenticationError:
        return "❌ Not authenticated. Please use tesla_login() first."
    except TeslaRateLimitError as e:
        return f"⏱️ {str(e)}"
    except Exception as e:
        logger.exception("Error closing windows")
        return f"❌ Error: {str(e)}"


# ==============================================================================
# Server Entry Points
# ==============================================================================


def serve(transport: str = "stdio", host: str = "0.0.0.0", port: int = 8001) -> None:
    """Serve the MCP server.

    Args:
        transport: "stdio", "sse", or "streamable-http" (default: stdio)
        host: Host to bind (default: 0.0.0.0)
        port: Port to bind (default: 8001)
    """
    if transport in ("sse", "streamable-http"):
        logger.info(f"Starting MCP server in {transport.upper()} mode on {host}:{port}")
        mcp.run(transport=transport, host=host, port=port)
    else:
        logger.info("Starting MCP server in stdio mode")
        mcp.run()


def main() -> None:
    """Entry point for mcp-tesla command (stdio mode)."""
    serve(transport="stdio")


def main_sse() -> None:
    """Entry point for mcp-tesla-sse command (SSE mode on /sse)."""
    import os

    host = os.getenv("MCP_HOST", "0.0.0.0")
    port = int(os.getenv("MCP_PORT", "8001"))
    serve(transport="sse", host=host, port=port)


def main_http() -> None:
    """Entry point for mcp-tesla-http command (HTTP mode on /mcp)."""
    serve(transport="streamable-http", host="0.0.0.0", port=8001)
