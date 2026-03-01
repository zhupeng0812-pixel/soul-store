"""
Bridge Server with Gateway Forwarding

This version actually forwards messages to a local OpenClaw Gateway,
making it a complete bridge solution.
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Dict, Optional, Any, Set
from contextlib import asynccontextmanager
import json
import uuid
import asyncio
import logging
import websockets

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Configuration
GATEWAY_URL = "ws://127.0.0.1:18789"  # Local OpenClaw Gateway
GATEWAY_TOKEN = ""  # Set if your Gateway requires auth


class ConnectionManager:
    """Manages WebSocket connections to clients and Gateway"""
    
    def __init__(self):
        # Client connections: user_id -> WebSocket
        self.clients: Dict[str, WebSocket] = {}
        # Gateway connection
        self.gateway_ws: Optional[websockets.WebSocketClientProtocol] = None
        self.gateway_connected = False
        # Pending responses: request_id -> asyncio.Event
        self.pending_responses: Dict[str, asyncio.Event] = {}
        self.response_data: Dict[str, dict] = {}
    
    async def connect_gateway(self):
        """Connect to local OpenClaw Gateway"""
        try:
            headers = {}
            if GATEWAY_TOKEN:
                headers["Authorization"] = f"Bearer {GATEWAY_TOKEN}"
            
            self.gateway_ws = await websockets.connect(
                GATEWAY_URL,
                extra_headers=headers
            )
            self.gateway_connected = True
            logger.info(f"Connected to Gateway: {GATEWAY_URL}")
            
            # Send connect frame
            connect_frame = {
                "type": "req",
                "id": "connect",
                "method": "connect",
                "params": {
                    "client": {
                        "id": "bridge-server",
                        "version": "1.0.0",
                        "platform": "linux",
                        "mode": "backend"
                    },
                    "role": "operator",
                    "scopes": ["operator.read", "operator.write"],
                    "caps": ["tool-events"]
                }
            }
            await self.gateway_ws.send(json.dumps(connect_frame))
            
            # Start gateway listener
            asyncio.create_task(self._gateway_listener())
            
        except Exception as e:
            logger.error(f"Failed to connect to Gateway: {e}")
            self.gateway_connected = False
    
    async def _gateway_listener(self):
        """Listen for messages from Gateway and forward to clients"""
        try:
            async for message in self.gateway_ws:
                try:
                    data = json.loads(message)
                    await self._handle_gateway_message(data)
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON from Gateway: {message[:100]}")
        except websockets.exceptions.ConnectionClosed:
            logger.warning("Gateway connection closed")
        except Exception as e:
            logger.error(f"Gateway listener error: {e}")
        finally:
            self.gateway_connected = False
            # Attempt reconnection
            await asyncio.sleep(5)
            await self.connect_gateway()
    
    async def _handle_gateway_message(self, data: dict):
        """Handle messages from Gateway"""
        msg_type = data.get("type")
        msg_id = data.get("id")
        
        if msg_type == "res" and msg_id in self.pending_responses:
            # This is a response to a pending request
            self.response_data[msg_id] = data
            self.pending_responses[msg_id].set()
        
        elif msg_type == "event":
            # Broadcast to all connected clients
            # In a real implementation, you'd route to specific clients
            logger.debug(f"Gateway event: {data.get('event')}")
    
    async def send_to_gateway(self, message: dict, timeout: float = 30.0) -> Optional[dict]:
        """Send message to Gateway and wait for response"""
        if not self.gateway_connected or not self.gateway_ws:
            raise HTTPException(status_code=503, detail="Gateway not connected")
        
        request_id = message.get("id", str(uuid.uuid4()))
        message["id"] = request_id
        
        # Create event for response
        response_event = asyncio.Event()
        self.pending_responses[request_id] = response_event
        
        try:
            await self.gateway_ws.send(json.dumps(message))
            
            # Wait for response
            await asyncio.wait_for(response_event.wait(), timeout=timeout)
            
            return self.response_data.pop(request_id, None)
        except asyncio.TimeoutError:
            raise HTTPException(status_code=504, detail="Gateway timeout")
        finally:
            self.pending_responses.pop(request_id, None)
            self.response_data.pop(request_id, None)
    
    def add_client(self, user_id: str, websocket: WebSocket):
        """Add a client connection"""
        # Disconnect existing client with same user_id
        if user_id in self.clients:
            logger.warning(f"Replacing existing connection for {user_id}")
        self.clients[user_id] = websocket
        logger.info(f"Client added: {user_id} (total: {len(self.clients)})")
    
    def remove_client(self, user_id: str):
        """Remove a client connection"""
        if user_id in self.clients:
            del self.clients[user_id]
            logger.info(f"Client removed: {user_id} (total: {len(self.clients)})")
    
    async def send_to_client(self, user_id: str, message: dict) -> bool:
        """Send message to a specific client"""
        if user_id not in self.clients:
            return False
        
        try:
            await self.clients[user_id].send_json(message)
            return True
        except Exception as e:
            logger.error(f"Failed to send to {user_id}: {e}")
            return False


# Create manager
manager = ConnectionManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifespan"""
    # Startup
    logger.info("Starting Bridge Server...")
    await manager.connect_gateway()
    yield
    # Shutdown
    logger.info("Shutting down Bridge Server...")
    if manager.gateway_ws:
        await manager.gateway_ws.close()


# Create FastAPI app
app = FastAPI(
    title="Bridge Server",
    version="1.0.0",
    lifespan=lifespan
)


class SendMessageRequest(BaseModel):
    """Request model for sending messages via HTTP API"""
    user_id: str = Field(..., description="Target client user_id")
    message: Dict[str, Any] = Field(..., description="Message to send")


class ForwardRequest(BaseModel):
    """Request to forward to Gateway"""
    method: str = Field(..., description="Method name")
    params: Dict[str, Any] = Field(default_factory=dict, description="Method parameters")
    timeout: float = Field(default=30.0, description="Timeout in seconds")


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "ok",
        "gateway_connected": manager.gateway_connected,
        "clients_count": len(manager.clients)
    }


@app.get("/clients")
async def list_clients():
    """List all connected clients"""
    return {
        "clients": [
            {"user_id": uid, "connected": True}
            for uid in manager.clients.keys()
        ],
        "count": len(manager.clients)
    }


@app.post("/send")
async def send_message(request: SendMessageRequest):
    """Send a message to a connected client via WebSocket"""
    success = await manager.send_to_client(request.user_id, request.message)
    
    if not success:
        raise HTTPException(status_code=404, detail=f"Client '{request.user_id}' not connected")
    
    return {
        "success": True,
        "user_id": request.user_id,
        "message_id": request.message.get("id")
    }


@app.post("/gateway/forward")
async def forward_to_gateway(request: ForwardRequest):
    """
    Forward a request to the local OpenClaw Gateway.
    
    This allows external applications to use the Gateway through this bridge.
    """
    message = {
        "type": "req",
        "method": request.method,
        "params": request.params
    }
    
    try:
        response = await manager.send_to_gateway(message, timeout=request.timeout)
        return {
            "success": True,
            "response": response
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gateway error: {str(e)}")


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: str = Query(..., description="Unique user identifier")
):
    """
    WebSocket endpoint for bridge-plugin connections.
    
    This receives messages from bridge-plugin and forwards them to Gateway.
    """
    await websocket.accept()
    manager.add_client(user_id, websocket)
    
    try:
        while True:
            # Receive from client
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "res",
                    "id": "error",
                    "ok": False,
                    "error": {"code": "INVALID_JSON", "message": "Invalid JSON"}
                })
                continue
            
            # Handle the message
            await handle_client_message(websocket, user_id, message)
            
    except WebSocketDisconnect:
        logger.info(f"Client disconnected: {user_id}")
    except Exception as e:
        logger.error(f"Error with client {user_id}: {e}")
    finally:
        manager.remove_client(user_id)


async def handle_client_message(websocket: WebSocket, user_id: str, message: dict):
    """Handle messages from bridge-plugin clients"""
    msg_type = message.get("type")
    msg_id = message.get("id", str(uuid.uuid4()))
    msg_method = message.get("method")
    
    logger.debug(f"From {user_id}: type={msg_type}, method={msg_method}")
    
    if msg_type == "req" and msg_method == "connect":
        # Handle connect frame locally
        await websocket.send_json({
            "type": "res",
            "id": msg_id,
            "ok": True,
            "payload": {"status": "connected", "protocol": 1}
        })
        return
    
    if msg_type == "ping":
        await websocket.send_text("pong")
        return
    
    # Forward other requests to Gateway
    if not manager.gateway_connected:
        await websocket.send_json({
            "type": "res",
            "id": msg_id,
            "ok": False,
            "error": {"code": "GATEWAY_OFFLINE", "message": "Gateway not connected"}
        })
        return
    
    try:
        # Forward to Gateway and wait for response
        response = await manager.send_to_gateway(message, timeout=30.0)
        
        if response:
            await websocket.send_json(response)
        else:
            await websocket.send_json({
                "type": "res",
                "id": msg_id,
                "ok": False,
                "error": {"code": "NO_RESPONSE", "message": "No response from Gateway"}
            })
    except Exception as e:
        logger.error(f"Error forwarding to Gateway: {e}")
        await websocket.send_json({
            "type": "res",
            "id": msg_id,
            "ok": False,
            "error": {"code": "FORWARD_ERROR", "message": str(e)}
        })


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main_full:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
