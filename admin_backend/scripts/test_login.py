import httpx
import json

BASE_URL = "http://localhost:8001"

def test_health():
    try:
        response = httpx.get(f"{BASE_URL}/health", timeout=5)
        print(f"Health Check: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    except Exception as e:
        print(f"Health Error: {e}")

def test_login():
    try:
        response = httpx.post(
            f"{BASE_URL}/api/auth/login",
            json={"username": "admin", "password": "admin123"},
            timeout=10
        )
        print(f"\nLogin: {response.status_code}")
        data = response.json()
        print(f"Response: {json.dumps(data, indent=2, ensure_ascii=False)}")
        return data.get("data", {}).get("access_token")
    except Exception as e:
        print(f"Login Error: {e}")
        return None

def test_me(token):
    try:
        response = httpx.get(
            f"{BASE_URL}/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
            timeout=5
        )
        print(f"\nGet Current User: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), indent=2, ensure_ascii=False)}")
    except Exception as e:
        print(f"Me Error: {e}")

if __name__ == "__main__":
    test_health()
    token = test_login()
    if token:
        test_me(token)
