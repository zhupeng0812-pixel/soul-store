#!/usr/bin/env python3
"""
Simple test client for bridge-server
"""
import asyncio
import websockets
import json
import sys


async def test_client(user_id: str, server_url: str = "ws://localhost:8000/ws"):
    """Test WebSocket connection to bridge server"""
    uri = f"{server_url}?user_id={user_id}"
    
    print(f"Connecting to {uri}...")
    
    async with websockets.connect(uri) as websocket:
        print(f"Connected as {user_id}")
        
        # Send connect frame
        connect_frame = {
            "type": "req",
            "id": "connect-1",
            "method": "connect",
            "params": {
                "client": {
                    "id": f"im:{user_id}",
                    "version": "1.0.0",
                    "platform": "linux",
                    "mode": "backend"
                },
                "role": "operator"
            }
        }
        await websocket.send(json.dumps(connect_frame))
        print(f"Sent: {json.dumps(connect_frame, indent=2)}")
        
        # Receive response
        response = await websocket.recv()
        print(f"Received: {response}")
        
        # Keep connection alive and print messages
        print("\nListening for messages (Ctrl+C to exit)...")
        try:
            while True:
                message = await websocket.recv()
                print(f"Received: {message}")
        except KeyboardInterrupt:
            print("\nDisconnecting...")


if __name__ == "__main__":
    user_id = sys.argv[1] if len(sys.argv) > 1 else "test-user"
    asyncio.run(test_client(user_id))
