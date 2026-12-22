import csv
import io
import os
import requests

API_URL = "https://www.vpngate.net/api/iphone/"
OUTPUT_DIR = "servers"
MAX_SERVERS = 10

os.makedirs(OUTPUT_DIR, exist_ok=True)

response = requests.get(
    API_URL,
    timeout=40,
    headers={"User-Agent": "Mozilla/5.0"}
)
response.raise_for_status()

text = response.content.decode("utf-8-sig", errors="replace")

lines = [
    line for line in text.splitlines()
    if line.strip() and not line.startswith("*")
]

if not lines:
    raise RuntimeError("VPN Gate returned an empty response")

reader = csv.DictReader(io.StringIO("\n".join(lines)))

print("CSV columns:", reader.fieldnames)

servers = []

for row in reader:
    try:
        host = (row.get("#HostName") or row.get("HostName") or "").strip()
        hostname = host if host.endswith(".opengw.net") else host + ".opengw.net"
        ip = (row.get("IP") or "").strip()
        country = (row.get("CountryLong") or "").strip()
        ping = int(row.get("Ping") or 0)
        speed = int(row.get("Speed") or 0)
        score = int(row.get("Score") or 0)

        if not host or not ip or ping <= 0 or speed <= 0:
            continue

        servers.append({
        "host": host,
        "hostname": hostname,
        "ip": ip,
            "country": country,
            "ping": ping,
            "speed": speed,
            "score": score
        })

    except (ValueError, TypeError):
        continue

servers.sort(key=lambda s: (s["ping"], -s["speed"]))

selected = servers[:MAX_SERVERS]

if not selected:
    raise RuntimeError("No valid servers found")

with open(
    f"{OUTPUT_DIR}/servers.csv",
    "w",
    newline="",
    encoding="utf-8"
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["host", "hostname", "ip", "country", "ping", "speed", "score"]
    )
    writer.writeheader()
    writer.writerows(selected)

print(f"Successfully saved {len(selected)} servers")
