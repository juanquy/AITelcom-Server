import requests
import os
import sys

def main():
    base_url = os.getenv("BASE_URL", "http://localhost:8080")
    username = os.getenv("ADMIN_USERNAME", "admin")
    password = os.getenv("ADMIN_PASSWORD", "")
    s = requests.Session()
    
    # Login
    print("Logging in...")
    r = s.post(f"{base_url}/login", data={"username": username, "password": password})
    if r.status_code != 200:
        print(f"Login failed: {r.status_code}")
        sys.exit(1)
    print("Login successful.")
    
    # Fetch Zabbix history
    item_id = "611032"
    print(f"Fetching history for item {item_id}...")
    r = s.get(f"{base_url}/api/zabbix/history", params={"item_ids": item_id, "limit": 10})
    
    print(f"Status: {r.status_code}")
    if r.status_code == 200:
        data = r.json()
        history = data.get("history", [])
        print(f"History items: {len(history)}")
        if history:
            print("Sample:", history[0])
    else:
        print("Error body:", r.text)

if __name__ == "__main__":
    main()
