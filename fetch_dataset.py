import csv
import json
import urllib.request
from datetime import datetime, timezone
# Change or add cities here: name, latitude, longitude
CITIES = [
    ("New York", 40.71, -74.01),
    ("London", 51.51, -0.13),
    ("Tokyo", 35.68, 139.69),
    ("Sydney", -33.87, 151.21),
]

VARIABLES = [
    "temperature_2m", "relative_humidity_2m", "dew_point_2m", "apparent_temperature",
    "precipitation_probability", "precipitation", "rain", "snowfall", "weather_code",
    "pressure_msl", "cloud_cover", "visibility", "wind_speed_10m",
    "wind_direction_10m", "wind_gusts_10m",
]
OUT = "live_dataset.csv"
fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

rows = []
for name, lat, lon in CITIES:
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        f"&hourly={','.join(VARIABLES)}"
        "&past_days=3&forecast_days=1&timezone=GMT"
    )
    with urllib.request.urlopen(url, timeout=30) as response:
        hourly = json.load(response)["hourly"]
    for i, time in enumerate(hourly["time"]):
        row = {"fetched_at": fetched_at, "city": name, "time": time}
        row.update({v: hourly[v][i] for v in VARIABLES})
        rows.append(row)

fields = ["fetched_at", "city", "time"] + VARIABLES
with open(OUT, "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)

print(f"Saved {len(rows)} rows, {len(fields)} columns to {OUT}")
