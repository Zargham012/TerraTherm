"""
================================================================
  TerraTherm — CENTRAL CONFIG — sab settings yahan se control hoti hain
================================================================

Yahan tum apni FortyGuard API key aur target location (city/state)
daaloge. Baqi sari files (fortyguard_client.py, main.py) isi file
se values uthati hain — tumhe kahin aur jaake edit karne ki
zaroorat nahi.
"""

# ----------------------------------------------------------------
# 1) FORTYGUARD API KEY
# ----------------------------------------------------------------
# Apni real API key yahan neeche "PUT_YOUR_KEY_HERE" ki jagah paste karo.
# Agar yahan khali/placeholder rahegi, code automatically MOCK MODE
# (synthetic/fake data) mein chala jayega taaki testing kar sako.
FORTYGUARD_API_KEY = "PUT_YOUR_KEY_HERE"

# FortyGuard docs se confirm karo yeh base URL sahi hai ya nahi.
FORTYGUARD_BASE_URL = "https://api.fortyguard.com"


# ----------------------------------------------------------------
# 2) LOCATION — kaunsi city/state ka data use karna hai
# ----------------------------------------------------------------
# FortyGuard ke paas United States ka poora ("full coverage") data hai,
# isliye hum ek US city choose kar rahe hain taky data milne ki
# guarantee ho. FortyGuard ne khud apne hackathon demo mein
# Phoenix, Arizona use kiya hai ("112°F, Extreme risk" example) —
# isliye yeh sabse safe/proven choice hai.
#
# Agar koi doosri US city try karni ho, bas neeche wale 3 values
# badal do (name + lat + lon).

CITY_NAME = "Phoenix, Arizona, USA"
CITY_CENTER_LAT = 33.4484
CITY_CENTER_LON = -112.0740

# Doosre options jo try kar sakte ho (bas upar wali 3 lines se replace karo):
#
# Miami, Florida, USA  (FortyGuard yahin se shuru hua tha)
#   lat = 25.7617, lon = -80.1918
#
# Las Vegas, Nevada, USA  (bohot garam, desert city)
#   lat = 36.1699, lon = -115.1398
#
# Los Angeles, California, USA
#   lat = 34.0522, lon = -118.2437


# ----------------------------------------------------------------
# 3) ROAD NETWORK MODE
# ----------------------------------------------------------------
# False = synthetic grid (fast, offline, testing k liye)
# True  = real OpenStreetMap streets (internet + `pip install osmnx` chahiye)
USE_REAL_OSM = False


# ----------------------------------------------------------------
# 4) ROUTING TUNING
# ----------------------------------------------------------------
# Higher = the algorithm trades off more distance to avoid heat.
# Real satellite tile data tends to have smaller temperature differences
# between nearby tiles than our mock data did, so this needs to be
# fairly high for the coolest-route effect to be visible on real data.
HEAT_WEIGHT = 150000.0

# ----------------------------------------------------------------
# 5) HEATMAP DATA RECENCY
# ----------------------------------------------------------------
# FortyGuard's real-time data has a short processing delay — requesting
# "right now" can return empty results. 2 days back is a safe default
# that's still close to real-time. Increase this if you ever see an
# empty-data warning in the terminal.
HEATMAP_DAYS_AGO = 2
