# MCP Tesla Fleet

🚗⚡ Model Context Protocol (MCP) server for controlling Tesla vehicles via the official Tesla Fleet API.

## Features

### Vehicle Information
- 🚗 List all vehicles in your account
- 📊 Get real-time vehicle data (battery, location, odometer, etc.)
- 🔋 Check charging status and manage charging
- 🌡️ Climate control information

### Vehicle Commands
- 🔐 Lock/unlock doors
- 📯 Honk horn and flash lights
- ❄️ Remote start climate control
- 🚪 Control trunk, frunk, windows
- ⚡ Start/stop charging and set charge limit
- 🔌 Open/close charge port

### Authentication
- OAuth 2.0 flow with Tesla Fleet API
- Secure token storage and refresh
- Support for multiple vehicles

## Installation

### From source

```bash
git clone https://github.com/yourusername/mcp-tesla-fleet.git
cd mcp-tesla-fleet
pip install -e .
```

### Using uv (recommended)

```bash
uv pip install mcp-tesla-fleet
```

## Configuration

### 1. Register your application with Tesla

1. Go to [Tesla Developer Portal](https://developer.tesla.com/)
2. Create a new application
3. Note your `CLIENT_ID` and `CLIENT_SECRET`
4. Set redirect URI to `http://localhost:8888/callback`

### 2. Set environment variables

```bash
export TESLA_CLIENT_ID="your_client_id"
export TESLA_CLIENT_SECRET="your_client_secret"
export TESLA_REDIRECT_URI="http://localhost:8888/callback"
```

### 3. LibreChat Configuration

Add to your LibreChat `librechat.yaml`:

```yaml
mcpServers:
  tesla:
    type: stdio
    command: mcp-tesla
    env:
      TESLA_CLIENT_ID: "${TESLA_CLIENT_ID}"
      TESLA_CLIENT_SECRET: "${TESLA_CLIENT_SECRET}"
      TESLA_REDIRECT_URI: "${TESLA_REDIRECT_URI}"
```

Or for HTTP mode:

```yaml
mcpServers:
  tesla:
    type: streamable-http
    url: http://localhost:8001/mcp/
    env:
      TESLA_CLIENT_ID: "${TESLA_CLIENT_ID}"
      TESLA_CLIENT_SECRET: "${TESLA_CLIENT_SECRET}"
```

## Usage

### Stdio mode (for LibreChat)

```bash
mcp-tesla
```

### HTTP mode (standalone server)

```bash
mcp-tesla-http
# Server runs on http://localhost:8001/mcp/
```

### SSE mode

```bash
mcp-tesla-sse
# Server runs on http://localhost:8000/sse
```

## Available Tools

### Authentication
- `tesla_login()` - Authenticate with Tesla via OAuth 2.0 browser flow
- `check_auth()` - Check current authentication status

### Vehicle Information
- `list_vehicles()` - List all vehicles in your account
- `get_vehicle_data(vehicle_id)` - Get complete vehicle data
- `get_charge_state(vehicle_id)` - Get battery and charging information
- `get_climate_state(vehicle_id)` - Get climate control status
- `get_drive_state(vehicle_id)` - Get location and driving data
- `get_vehicle_state(vehicle_id)` - Get door locks, windows, trunk status

### Vehicle Commands
- `wake_vehicle(vehicle_id)` - Wake up the vehicle
- `honk_horn(vehicle_id)` - Honk the horn
- `flash_lights(vehicle_id)` - Flash the lights
- `lock_doors(vehicle_id)` - Lock all doors
- `unlock_doors(vehicle_id)` - Unlock all doors
- `start_climate(vehicle_id, temp_celsius)` - Start climate control
- `stop_climate(vehicle_id)` - Stop climate control
- `set_temperature(vehicle_id, driver_temp, passenger_temp)` - Set cabin temperature
- `open_trunk(vehicle_id)` - Open rear trunk
- `open_frunk(vehicle_id)` - Open front trunk
- `start_charging(vehicle_id)` - Start charging
- `stop_charging(vehicle_id)` - Stop charging
- `set_charge_limit(vehicle_id, percent)` - Set charge limit (50-100%)
- `open_charge_port(vehicle_id)` - Open charge port door
- `close_charge_port(vehicle_id)` - Close charge port door

## Example Conversations

**With LLM (via LibreChat):**

```
User: "Is my Tesla charged?"
Assistant: *calls get_charge_state()* 
"Your Model 3 is at 85% battery with 255 miles of range. It's not currently charging."

User: "Lock my car and set the climate to 21°C"
Assistant: *calls lock_doors() and start_climate()*
"Done! Your Tesla is now locked and the climate control is set to 21°C."

User: "Where is my car parked?"
Assistant: *calls get_drive_state()*
"Your Model 3 is parked at 123 Main St, San Francisco, CA. Last seen 5 minutes ago."
```

## Security Notes

- 🔐 Tokens are stored locally in `~/.tesla/credentials.json`
- 🔒 Never commit your `CLIENT_ID` and `CLIENT_SECRET` to version control
- 🌐 Use environment variables for sensitive configuration
- ⚠️ Be cautious with vehicle commands - they control your actual car!

## Tesla Fleet API Documentation

Official documentation: https://developer.tesla.com/docs/fleet-api

## Development

```bash
# Install with dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Format code
black src/
ruff check src/ --fix

# Type checking
mypy src/
```

## Rate Limits

Tesla Fleet API has rate limits:
- **Vehicle Commands**: 20 requests per day per vehicle
- **Vehicle Data**: 200 requests per day per vehicle
- **Wake Vehicle**: 5 requests per minute per vehicle

This MCP server implements intelligent caching to minimize API calls.

## Troubleshooting

**Authentication fails:**
- Verify your `CLIENT_ID` and `CLIENT_SECRET`
- Check that redirect URI matches exactly
- Ensure your Tesla account has access to Fleet API

**Vehicle not responding:**
- Vehicle may be asleep - use `wake_vehicle()` first
- Check internet connectivity in vehicle
- Verify vehicle is not in Service Mode

**Rate limit errors:**
- Commands are limited by Tesla's API
- Wait a few minutes before retrying
- Use `get_vehicle_data()` instead of multiple individual calls

## License

MIT License - see LICENSE file for details

## Contributing

Contributions welcome! Please open an issue or PR.

## Disclaimer

⚠️ This is an unofficial Tesla integration. Use at your own risk. The author is not responsible for any damage or issues caused by using this software with your Tesla vehicle.
