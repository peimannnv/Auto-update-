import csv
import io
import json
import base64
import os
import requests

API_URL = "https://www.vpngate.net/api/iphone/"
OUTPUT_DIR = "servers"
MAX_SERVERS = 10

os.makedirs(OUTPUT_DIR, exist_ok=True)

response = requests.get(API_URL, timeout=40)
response.raise_for_status()

text = response.content.decode("utf-8-sig", errors="replace")
lines = [line for line in text.splitlines() if not line.startswith("*")]

reader = csv.DictReader(io.StringIO("\n".join(lines)))
servers = []

for row in reader:
    try:
        host = row.get("HostName", "").strip()
        ping = int(row.get("Ping", "0") or 0)
        speed = int(row.get("Speed", "0") or 0)
        port = "443"

        if not host or ping <= 0 or speed <= 0:
            continue

        servers.append({
            "host": host,
            "ping": ping,
            "speed": speed,
            "country": row.get("CountryLong", ""),
            "score": int(row.get("Score", "0") or 0)
        })
    except (ValueError, TypeError):
        continue

servers.sort(
    key=lambda s: (
        -s["score"],
        s["ping"],
        -s["speed"]
    )
)

selected = servers[:MAX_SERVERS]

if not selected:
    raise RuntimeError("No valid VPN Gate servers found")

profiles = []

for i, server in enumerate(selected, 1):
    profiles.append({
        "name": f"VPN Gate {i} - {server['country']}",
        "server": server["host"],
        "port": "443",
        "proto": 1,
        "hub": "vpngate",
        "username": "vpn",
        "password": base64.b64encode(b"vpn").decode(),
        "passwordType": 0,
        "authType": 0,
        "tlsCheck": True,
        "autoReconnect": True,
        "autoUpgrade": True
    })

profile_file = {
    "encrypted": False,
    "version": 1,
    "profiles": profiles
}

with open(f"{OUTPUT_DIR}/vpngate.vpn", "w", encoding="utf-8") as f:
    json.dump(profile_file, f, ensure_ascii=False, indent=2)

with open(f"{OUTPUT_DIR}/servers.csv", "w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(
        f,
        fieldnames=["host", "country", "ping", "speed", "score"]
    )
    writer.writeheader()
    writer.writerows(selected)

print(f"Created {len(profiles)} VPN profiles")
