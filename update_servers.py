
import json
import csv
import io
import os
import re
import requests
from bs4 import BeautifulSoup

API_URL = "https://www.vpngate.net/api/iphone/"
WEB_URL = "https://www.vpngate.net/en/"
OUTPUT_DIR = "servers"
MAX_SERVERS = 10

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Get server information from VPN Gate API
response = requests.get(API_URL, headers=HEADERS, timeout=40)
response.raise_for_status()

text = response.content.decode("utf-8-sig", errors="replace")
lines = [
    line for line in text.splitlines()
    if line.strip() and not line.startswith("*")
]

reader = csv.DictReader(io.StringIO("\n".join(lines)))

api_servers = {}
for row in reader:
    ip = (row.get("IP") or "").strip()
    if not ip:
        continue

    try:
        api_servers[ip] = {
            "host": (row.get("#HostName") or row.get("HostName") or "").strip(),
            "ip": ip,
            "country": (row.get("CountryLong") or "").strip(),
            "ping": int(row.get("Ping") or 0),
            "speed": int(row.get("Speed") or 0),
            "score": int(row.get("Score") or 0)
        }
    except (ValueError, TypeError):
        continue

# Get official SSTP hostnames from VPN Gate website
page = requests.get(WEB_URL, headers=HEADERS, timeout=40)
page.raise_for_status()

soup = BeautifulSoup(page.text, "html.parser")

ipv4_pattern = re.compile(
    r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"
)

sstp_pattern = re.compile(
    r"SSTP\s*Hostname\s*:\s*"
    r"([a-zA-Z0-9.-]+\.opengw\.net(?::\d+)?)",
    re.IGNORECASE
)

selected = []
seen = set()

for tr in soup.find_all("tr"):
    row_text = " ".join(tr.stripped_strings)

    match = sstp_pattern.search(row_text)
    if not match:
        continue

        sstp_hostname = match.group(1).strip()

    if sstp_hostname.lower() == "opengw.opengw.net":
        continue

    # No suffix means the default SSTP port 443
    if ":" in sstp_hostname:
        port = int(sstp_hostname.rsplit(":", 1)[1])
    else:
        port = 443

    if port != 443:
        continue

    # Match the website row with the API using its IP
    row_ip = None
    for candidate_ip in ipv4_pattern.findall(row_text):
        if candidate_ip in api_servers:
            row_ip = candidate_ip
            break

    if not row_ip:
        continue

    server = api_servers[row_ip]

    if server["ping"] <= 0 or server["speed"] <= 0:
        continue

    if sstp_hostname in seen:
        continue

    seen.add(sstp_hostname)

    selected.append({
        "host": server["host"],
        "hostname": sstp_hostname,
        "ip": server["ip"],
        "country": server["country"],
        "ping": server["ping"],
        "speed": server["speed"],
        "score": server["score"]
    })

selected.sort(key=lambda s: (s["ping"], -s["speed"]))
selected = selected[:MAX_SERVERS]

if not selected:
    raise RuntimeError(
        "No matching SSTP servers on port 443 were found."
    )

with open(
    f"{OUTPUT_DIR}/servers.csv",
    "w",
    newline="",
    encoding="utf-8"
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=[
            "host", "hostname", "ip",
            "country", "ping", "speed", "score"
        ]
    )
    writer.writeheader()
    writer.writerows(selected)

print(f"Successfully saved {len(selected)} SSTP servers on port 443")
for server in selected:
    print(server["hostname"], server["country"], server["ping"])

# Create an SSTP Connect profile for the best server
best = selected[0]

profile = {
    "natt": False,
    "autoReconnect": True,
    "udpAccel": False,
    "server": best["hostname"],
    "maxTCP": 2,
    "proto": 1,
    "name": "VPN Gate Auto",
    "logLevel": 0,
    "disableOldTLS": False,
    "sleepAction": 1,
    "tlsCheck": True,
    "authType": 0,
    "defaultRoute": True,
    "randomIID": False,
    "stayAwake": False,
    "port": "443",
    "hub": "vpngate",
    "ondemand": False,
    "autoUpgrade": True,
    "tunnelIPVersion": 0
}

vpn_data = {
    "profiles": [profile],
    "version": 1,
    "encrypted": False
}

with open(f"{OUTPUT_DIR}/vpngate.vpn", "w", encoding="utf-8") as f:
    json.dump(vpn_data, f, ensure_ascii=False, separators=(",", ":"))

print("Successfully created SSTP Connect profile:", best["hostname"])
