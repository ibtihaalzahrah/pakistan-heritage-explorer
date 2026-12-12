import requests

OSRM_URL = "https://router.project-osrm.org/route/v1/driving"
TIMEOUT_SECONDS = 6


def road_distance(from_lat, from_lon, to_lat, to_lon):
    """
    Road distance in km and driving time in minutes, from OSRM.
    Returns None if the service is unreachable or finds no route.
    """
    url = f"{OSRM_URL}/{from_lon},{from_lat};{to_lon},{to_lat}"
    try:
        r = requests.get(url, params={"overview": "false"}, timeout=TIMEOUT_SECONDS)
        r.raise_for_status()
        data = r.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            return None
        route = data["routes"][0]
        return {
            "km": route["distance"] / 1000,
            "minutes": route["duration"] / 60,
        }
    except (requests.RequestException, ValueError, KeyError):
        return None