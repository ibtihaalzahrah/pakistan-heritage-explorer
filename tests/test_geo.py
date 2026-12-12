from geo import haversine_km, nearest_neighbour_route


def test_same_point_is_zero():
    assert abs(haversine_km(31.5, 74.3, 31.5, 74.3)) < 1e-9


def test_lahore_to_karachi_is_roughly_1000_km():
    d = haversine_km(31.5204, 74.3587, 24.8607, 67.0011)
    assert 900 < d < 1100


def test_route_visits_every_site_once():
    sites = [
        {"name": "A", "latitude": 31.5, "longitude": 74.3},
        {"name": "B", "latitude": 31.6, "longitude": 74.4},
        {"name": "C", "latitude": 24.8, "longitude": 67.0},
    ]
    route, total = nearest_neighbour_route(sites)
    assert len(route) == 3
    assert {s["name"] for s in route} == {"A", "B", "C"}
    assert total > 0