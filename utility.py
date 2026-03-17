# Importing Packages
import os
import requests
import configparser

from datetime import datetime
from zoneinfo import ZoneInfo
from huggingface_hub import InferenceClient
from timezonefinder import TimezoneFinder


# Reading the config file
creds_config = configparser.ConfigParser()
creds_config.read('config.ini')

# Setting up the Hugging Face Token
keys = dict(creds_config.items('keys'))
hf_token = keys['hf_token']
os.environ["HF_TOKEN"] = hf_token

# Create the 'portraits' folder, if not existing - to store the AI generated city portraits
os.makedirs('portraits', exist_ok=True)

# Initialize the HuggingFace model
client = InferenceClient()


def get_coordinates(location):
    """
        Use Geocoding API to get the latitude and longitude of a location
    """
    geo_url = "https://geocoding-api.open-meteo.com/v1/search"
    params = {
        "name": location,
        "count": 1,
        "language": "en",
        "format": "json"
    }

    geo_response = requests.get(geo_url, params=params).json()
    coordinates = geo_response["results"][0]
    latitude, longitude = coordinates["latitude"], coordinates["longitude"]
    return latitude, longitude


def get_weather(location, latitude, longitude):
    """
        Use Meteo weather API to return temperature in the specified location (latitude, longitude)
    """

    try:
        # Get the temperature with the coordinates
        weather_url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current_weather": "true"
        }

        weather_data = requests.get(weather_url, params=params).json()

        # Extract current weather information
        current_temp = weather_data['current_weather']['temperature']
        units = weather_data['current_weather_units']['temperature']
        weather_response = f"""Current temperature in {location} is {current_temp}{units}"""

        return weather_response

    except Exception as err:
        return f"Weather API did not respond: {err}"


def get_time(location, latitude, longitude):
    """
        Use TimeZoneFinder + ZoneInfo to return current time in the specified location (latitude, longitude)
    """

    try:
        # Get timezone from coordinates
        tf = TimezoneFinder()
        timezone_str = tf.timezone_at(lat=latitude, lng=longitude)

        if timezone_str is None:
            return f"Could not determine timezone for: {location}"

        # Get current time
        tz = ZoneInfo(timezone_str)
        current_time = datetime.now(tz)

        time_response = f"""Current time in {location} is {current_time.strftime("%Y-%m-%d %H:%M:%S %Z")}"""

        return time_response

    except Exception as err:
        return f"Unable to retrieve current time for {location}: {err}"


def generate_portrait(location, temperature, time, visual_theme="cinematic"):
    """
    Combines weather and time data into a prompt for image generation.
    """
    # Create a descriptive prompt based on the tool inputs
    image_prompt = (
        f"A wide-angle {visual_theme} landscape view of the city of {location}. "
        f"The atmosphere reflects a temperature of {temperature} and the lighting "
        f"matches the time of day: {time}. High detail, 8k resolution."
    )

    try:
        image = client.text_to_image(
            image_prompt,
            width=1024,
            height=576,
            model="black-forest-labs/FLUX.1-schnell"
        )

        parsed_location = location.replace(" ", "_")
        image_path = f"portraits/{parsed_location}_portrait.png"
        image.save(image_path)

        # Return a JSON string containing both the path and the prompt
        return {
            "image_path": image_path,
            "prompt_used": image_prompt
        }

    except Exception as e:
        return f"Failed to generate image: {e}"


if __name__ == "__main__":
    location = "New York"

    latitude, longitude = get_coordinates(location)
    weather_response = get_weather(location, latitude, longitude)
    time_response = get_time(location, latitude, longitude)

    print(f"""Coordinates of {location} are {latitude, longitude}""")
    print(weather_response)
    print(time_response)