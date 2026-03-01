#!/usr/bin/env python3
"""
Test HTTP API endpoints
"""
import requests
import json
import sys

BASE_URL = "http://localhost:8000"


def test_health():
    """Test health endpoint"""
    print("Testing /health...")
    r = requests.get(f"{BASE_URL}/health")
    print(f"Status: {r.status_code}")
    print(f"Response: {r.json()}")
    print()


def test_clients():
    """Test clients endpoint"""
    print("Testing /clients...")
    r = requests.get(f"{BASE_URL}/clients")
    print(f"Status: {r.status_code}")
    print(f"Response: {r.json()}")
    print()


def test_send(user_id: str):
    """Test send endpoint"""
    print(f"Testing /send to user_id={user_id}...")
    
    message = {
        "type": "req",
        "id": "test-123",
        "method": "agent",
        "params": {
            "text": "Hello from HTTP API"
        }
    }
    
    r = requests.post(
        f"{BASE_URL}/send",
        json={"user_id": user_id, "message": message}
    )
    print(f"Status: {r.status_code}")
    print(f"Response: {r.json()}")
    print()


def test_gateway_forward():
    """Test gateway forward endpoint"""
    print("Testing /gateway/forward...")
    
    r = requests.post(
        f"{BASE_URL}/gateway/forward",
        json={
            "method": "health",
            "params": {},
            "timeout": 10.0
        }
    )
    print(f"Status: {r.status_code}")
    print(f"Response: {r.json()}")
    print()


if __name__ == "__main__":
    print("Bridge Server HTTP API Tests\n")
    print("=" * 50)
    
    test_health()
    test_clients()
    
    # Test send if user_id provided
    if len(sys.argv) > 1:
        test_send(sys.argv[1])
    else:
        print("Skipping /send test (no user_id provided)")
        print("Usage: python test_http.py <user_id>\n")
    
    test_gateway_forward()
