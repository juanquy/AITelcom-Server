import asyncio
import os
import sys
from services.server.integrations.zabbix_client import ZabbixClient

async def main():
    # Was a hardcoded live API token committed to this repo. Read it from the
    # environment; the token itself still needs rotating at the Zabbix side.
    url = os.getenv("ZABBIX_URL", "https://zabbix.kwikom.com")
    token = os.getenv("ZABBIX_API_TOKEN", "")
    if not token:
        print("Set ZABBIX_API_TOKEN (and optionally ZABBIX_URL) first.")
        sys.exit(1)
    client = ZabbixClient(url, token)
    
    print(f"Connecting to {url}...")
    try:
        # Get active problems
        probs = client.get_active_problems()
        print(f"Active problems count: {len(probs)}")
        
        if probs:
            p = probs[0]
            print(f"Sample problem: {p['name']} (Trigger ID: {p['objectid']})")
            
            # Get items for this trigger
            items = client.get_trigger_items(p['objectid'])
            if items:
                print("\n--- Valid Item IDs for Graph ---")
                for i in items:
                    print(f"Item: {i['name']} (ID: {i['itemid']}) - Last Value: {i['lastvalue']} {i['units']}")
            else:
                print("No items found for this trigger.")
        else:
            print("No active problems found to derive items from.")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
