#!/usr/bin/env python3
import asyncio
import httpx

async def test_ollama():
    url = "http://localhost:11434/v1/chat/completions"
    payload = {
        "model": "llama3.1:8b",
        "messages": [{"role": "user", "content": "hello"}],
        "max_tokens": 50,
        "temperature": 0.2
    }
    
    print(f"Testing connection to: {url}")
    print(f"Payload: {payload}")
    
    try:
        async with httpx.AsyncClient(timeout=30.0, verify=False) as client:
            print("Client created, making POST request...")
            resp = await client.post(url, json=payload)
            print(f"Response status: {resp.status_code}")
            print(f"Response: {resp.json()}")
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_ollama())
