
import csv
import json
import os
import urllib.request

# Example location: New York City. Change latitude and longitude for another place.
URL = (
    "https://api.open-meteo.com/v1/forecast"
    "?latitude=40.71&longitude=-74.01"
    "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m"
    "&timezone=auto"
)
OUT = "live_weather.csv"
FIELDS = ["time", "temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"]

with urllib.request.urlopen(URL, timeout=30) as response:
    current = json.load(response)["current"]

is_new = not os.path.exists(OUT)
with open(OUT, "a", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=FIELDS)
    if is_new:
        writer.writeheader()
    writer.writerow({k: current[k] for k in FIELDS})

print("Recorded reading for:", current["time"])
