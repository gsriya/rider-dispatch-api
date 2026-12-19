from app.dispatch import distance_km, eta_minutes, nearest_riders


def test_distance_same_point_is_zero():
    assert distance_km(51.5, -0.1, 51.5, -0.1) == 0


def test_distance_london_to_oxford_roughly_80km():
    d = distance_km(51.5074, -0.1278, 51.7520, -1.2577)
    assert 75 < d < 85


def test_nearest_riders_picks_closest_first():
    riders = [(1, 51.60, -0.10), (2, 51.501, -0.101), (3, 51.55, -0.10)]
    result = nearest_riders(riders, 51.50, -0.10, k=2)
    assert [r[1] for r in result] == [2, 3]


def test_nearest_riders_empty():
    assert nearest_riders([], 51.5, -0.1) == []


def test_eta_waits_for_food_prep():
    # rider is right next to the shop, so ETA is prep time + ride
    assert eta_minutes(0, 2.5) == 10 + 10.0
