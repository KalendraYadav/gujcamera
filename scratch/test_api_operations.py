import requests
import json

BASE_URL = "http://localhost:8080"
TOKEN = "544e3c1c81f26ec92bddab6f62067ce17ed608e0"
HEADERS = {
    "Authorization": f"Token {TOKEN}",
    "Content-Type": "application/json"
}

# 1. Check projects
resp = requests.get(f"{BASE_URL}/api/projects", headers=HEADERS)
print("Projects status:", resp.status_code)
projects = resp.json().get("results", [])
for p in projects:
    print(f"Project ID={p['id']}, Title={p['title']}")
