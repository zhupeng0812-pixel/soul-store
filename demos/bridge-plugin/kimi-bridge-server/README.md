# Bridge Server

A minimal bridge server for OpenClaw bridge-plugin.

## Quick Start

### 1. Install Dependencies

```bash
cd bridge-server
pip install -r requirements.txt
```

### 2. Start Server

**Minimal version** (no Gateway forwarding):
```bash
python main.py
```

**Full version** (forwards to local OpenClaw Gateway):
```bash
python main_full.py
```

Server starts on:
- HTTP API: http://0.0.0.0:8000
- WebSocket: ws://0.0.0.0:8000/ws

### 3. Test Connection

**Test WebSocket (in terminal 1):**
```bash
python test_client.py my-user-id
```

**Test HTTP API (in terminal 2):**
```bash
# After test_client connects
python test_http.py my-user-id
```

## API Documentation

### WebSocket Endpoint

```
ws://localhost:8000/ws?user_id=your_user_id
```

**Connect Frame (send first):**
```json
{
  "type": "req",
  "id": "connect",
  "method": "connect",
  "params": {
    "client": {
      "id": "im:your_user_id",
      "version": "1.0.0",
      "platform": "linux",
      "mode": "backend"
    },
    "role": "operator"
  }
}
```

### HTTP Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/clients` | GET | List connected clients |
| `/send` | POST | Send message to client |
| `/gateway/forward` | POST | Forward to Gateway (full version) |

**POST /send:**
```bash
curl -X POST http://localhost:8000/send \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "my-user-id",
    "message": {
      "type": "req",
      "id": "uuid",
      "method": "agent",
      "params": {"text": "Hello"}
    }
  }'
```

**POST /gateway/forward:**
```bash
curl -X POST http://localhost:8000/gateway/forward \
  -H "Content-Type: application/json" \
  -d '{
    "method": "health",
    "params": {},
    "timeout": 30
  }'
```

## Architecture

```
┌─────────────────┐      WS      ┌─────────────┐      WS      ┌─────────────────┐
│  bridge-plugin   │◄────────────►│ bridge-server│◄────────────►│  OpenClaw       │
│ (your server)    │              │ (this code)  │              │  Gateway        │
└─────────────────┘              └──────┬──────┘              └─────────────────┘
                                        │
                                        │ HTTP API
                                        ▼
                                  ┌─────────────┐
                                  │  Your App   │
                                  │ (send msgs) │
                                  └─────────────┘
```

## Configuration

Edit `main_full.py` to configure:

```python
GATEWAY_URL = "ws://127.0.0.1:18789"  # Your OpenClaw Gateway
GATEWAY_TOKEN = ""                     # Auth token if needed
```

## Files

| File | Description |
|------|-------------|
| `main.py` | Minimal version, no Gateway forwarding |
| `main_full.py` | Full version with Gateway forwarding |
| `test_client.py` | WebSocket test client |
| `test_http.py` | HTTP API test script |

## License

MIT
