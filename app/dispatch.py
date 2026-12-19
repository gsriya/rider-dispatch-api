import heapq
import math

AVG_SPEED_KMH = 15  # rough bike speed in London traffic
PREP_MINUTES = 10   # default food prep time


def distance_km(lat1, lon1, lat2, lon2):
    # haversine formula
    r = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_riders(riders, lat, lon, k=3):
    # riders: list of (id, lat, lon). returns k closest as (km, id), using a heap
    return heapq.nsmallest(k, ((distance_km(lat, lon, r[1], r[2]), r[0]) for r in riders))


def eta_minutes(rider_to_shop_km, shop_to_customer_km, prep=PREP_MINUTES):
    # rider can't leave the shop before food is ready
    to_shop = rider_to_shop_km / AVG_SPEED_KMH * 60
    to_customer = shop_to_customer_km / AVG_SPEED_KMH * 60
    return round(max(to_shop, prep) + to_customer, 1)
