import sys
import os
import asyncio

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from services.server.settings import load_settings
from services.server.integrations.zabbix_client import ZabbixClient

async def test_connection():
    print("Loading settings...")
    settings = load_settings()
    print(f"URL: {settings.zabbix_url}")
    print(f"Token: {settings.zabbix_api_token[:5]}... (masked)")
    
    if not settings.zabbix_url or not settings.zabbix_api_token:
        print("Error: Zabbix not configured in settings")
        return

    client = ZabbixClient(settings.zabbix_url, settings.zabbix_api_token)
    
    print("\nTesting connection (get_all_items)...")
    try:
        # Run the synchronous method (assuming ZabbixClient is sync based on main.py usage)
        # Wait, main.py calls it synchronously: items = client.get_all_items(limit=500)
        # But let's check if ZabbixClient is async or sync.
        # Based on main.py: client = ZabbixClient(...) -> items = client.get_all_items(...)
        # It seems synchronous.
        
        items = client.get_all_items(limit=5)
        print(f"Success! Retrieved {len(items)} items.")
        for item in items:
            print(f" - {item.get('name')} (ID: {item.get('itemid')})")
            
    except Exception as e:
        print(f"Connection failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # If ZabbixClient is async, we need asyncio.run
    # Let's check ZabbixClient source first to be sure, but main.py usage suggests sync.
    # Actually, main.py is async def, but calls client.get_all_items directly without await?
    # Let's check main.py again.
    # Line 1014: items = client.get_all_items(limit=500)
    # So it's synchronous.
    asyncio.run(test_connection())
