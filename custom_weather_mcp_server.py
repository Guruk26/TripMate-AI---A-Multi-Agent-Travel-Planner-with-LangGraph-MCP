# FastMCP server exposing OpenWeather current weather and forecast tools over MCP
from mcp.server.fastmcp import FastMCP
import requests
import os 
from dotenv import load_dotenv

# Load environment variables (such as OPENWEATHER_API_KEY) from .env
load_dotenv()

# Initialize the MCP server instance
mcp = FastMCP("Weather MCP Server")

# Read the OpenWeather API key from the environment
OPENWEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")


@mcp.tool()
def get_current_weather(city: str):
    """Fetch current weather metrics for a given city using OpenWeather."""
    # Request current weather in metric units (Celsius, m/s)
    response = requests.get(
        "https://api.openweathermap.org/data/2.5/weather",
        params={
            "q": city,
            "appid": OPENWEATHER_API_KEY,
            "units": "metric"
        }
    )

    data = response.json()

    # Return raw API error payload if the request did not succeed
    if response.status_code != 200:
        return data

    # Extract and normalize the key weather fields for the caller
    return {
        "city": data["name"],
        "temperature_c": data["main"]["temp"],
        "feels_like_c": data["main"]["feels_like"],
        "humidity": data["main"]["humidity"],
        "condition": data["weather"][0]["description"],
        "wind_speed": data["wind"]["speed"]
    }


@mcp.tool()
def get_forecast(city: str):
    """Fetch a short-range weather forecast for a given city using OpenWeather."""
    # OpenWeather 5-day / 3-hour forecast endpoint
    url = (
        "https://api.openweathermap.org/data/2.5/forecast"
    )

    params = {
        "q": city,
        "appid": OPENWEATHER_API_KEY,
        "units": "metric"
    }

    response = requests.get(
        url,
        params=params
    )

    data = response.json()

    forecast = []

    # Return first 5 forecast entries
    for item in data["list"][:5]:

        forecast.append(
            {
                "datetime": item["dt_txt"],
                "temperature": item["main"]["temp"],
                "weather": item["weather"][0]["description"]
            }
        )

    return {
        "city": city,
        "forecast": forecast
    }


# Start the MCP server over stdio when executed directly
if __name__ == "__main__":
    mcp.run()