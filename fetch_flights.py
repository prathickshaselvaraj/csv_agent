import csv
import json
import os
import urllib.request
from datetime import datetime, timezone

URL = "https://opensky-network.org/api/states/all"
OUT = "live_flights.csv"
FIELDS = [
    "fetched_at", "icao24", "callsign", "origin_country", "time_position",
    "last_contact", "longitude", "latitude", "baro_altitude", "on_ground",
    "velocity", "true_track", "vertical_rate", "geo_altitude", "squawk",
]

request = urllib.request.Request(URL, headers={"User-Agent": "csv-agent-student"})
with urllib.request.urlopen(request, timeout=30) as response:
    data = json.load(response)

fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
states = data["states"] or []

is_new = not os.path.exists(OUT)
with open(OUT, "a", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    if is_new:
        writer.writerow(FIELDS)
    for s in states:
        writer.writerow([fetched_at, s[0], (s[1] or "").strip(), s[2], s[3], s[4],
                         s[5], s[6], s[7], s[8], s[9], s[10], s[11], s[13], s[14]])

print(f"Recorded {len(states)} aircraft at {fetched_at}")
