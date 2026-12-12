import math

EARTH_RADIUS_KM = 6371.0


def haversine_km(lat1, lon1, lat2, lon2):
    """Straight-line distance in km between two points on the Earth's surface."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (math.sin(d_phi / 2) ** 2
         + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def nearest_neighbour_route(sites, start=0):
    """
    Order sites by always moving to the nearest unvisited one.
    sites: list of dicts with 'latitude' and 'longitude'.
    Returns (ordered_sites, total_km).
    """
    if not sites:
        return [], 0.0

    unvisited = list(range(len(sites)))
    current = unvisited.pop(start)
    route = [current]
    total_km = 0.0

    while unvisited:
        here = sites[current]
        best_i = min(
            unvisited,
            key=lambda i: haversine_km(
                here["latitude"], here["longitude"],
                sites[i]["latitude"], sites[i]["longitude"],
            ),
        )
        best = sites[best_i]
        total_km += haversine_km(
            here["latitude"], here["longitude"],
            best["latitude"], best["longitude"],
        )
        unvisited.remove(best_i)
        route.append(best_i)
        current = best_i

    return [sites[i] for i in route], total_km