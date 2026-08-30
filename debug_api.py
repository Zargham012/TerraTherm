"""
Debug script v3 — ab jab humein Network tab se asal domain mil chuka hai
(dashboard-api.apps.fortyguard.com), yeh script us domain ko tumhari
Temperature API key k sath, kai auth header names try karke check karta hai.

Run: python debug_api.py
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "backend"))

import requests
import config

print("=" * 70)
print("DEBUG v3: Trying the discovered dashboard-api domain")
print("=" * 70)

api_key = config.FORTYGUARD_API_KEY
print(f"API key (first 6 chars): {api_key[:6]}..." if api_key and api_key != "PUT_YOUR_KEY_HERE" else "API key: NOT SET")
print()

base_urls = [
    "https://dashboard-api.apps.fortyguard.com",
    "https://api.apps.fortyguard.com",
]

payload = {"latitude": 33.4484, "longitude": -112.0740}

header_variants = {
    "api-key": {"api-key": api_key},
    "token": {"token": api_key},
    "Authorization Bearer": {"Authorization": f"Bearer {api_key}"},
}

candidate_paths = [
    "/v1/heat-intelligence",
    "/heat-intelligence",
    "/temperature",
    "/v1/temperature",
    "/heatmaps",
    "/env-parameters",
]

for base in base_urls:
    for path in candidate_paths:
        url = f"{base}{path}"
        for header_name, headers in header_variants.items():
            headers = {**headers, "Content-Type": "application/json", "Accept": "application/json"}
            try:
                resp = requests.post(url, json=payload, headers=headers, timeout=10)
                if resp.status_code != 404:
                    print(f"[{resp.status_code}] POST {url}  (header: {header_name})")
                    print(f"   Body: {resp.text[:300]}")
                    print()
            except Exception:
                pass
            try:
                resp = requests.get(url, headers=headers, timeout=10)
                if resp.status_code != 404:
                    print(f"[{resp.status_code}] GET  {url}  (header: {header_name})")
                    print(f"   Body: {resp.text[:300]}")
                    print()
            except Exception:
                pass

print("=" * 70)
print("Done. Copy this ENTIRE output and share it.")
print("If NOTHING printed above (besides the header lines), it means")
print("every combination returned 404 — share that too, it's useful info.")
print("=" * 70)
