"""
Bridge Server - Minimal WebSocket bridge for OpenClaw
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Dict, Optional, Any
import json
import uuid
import asyncio
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(title="Bridge Server", version="1.0.0")

# Store connected clients: user_id -> WebSocket
connected_clients: Dict[str, WebSocket] = {}


class SendMessageRequest(BaseModel):
    """Request model for sending messages via HTTP API"""
    user_id: str
    message: Dict[str, Any]


class ClientInfo(BaseModel):
    """Client connection info"""
    user_id: str
    connected: bool


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "ok",
        "clients_count": len(connected_clients)
    }


@app.get("/clients")
async def list_clients():
    """List all connected clients"""
    return {
        "clients": [
            {"user_id": uid, "connected": True}
            for uid in connected_clients.keys()
        ],
        "count": len(connected_clients)
    }


@app.post("/send")
async def send_message(request: SendMessageRequest):
    """
    Send a message to a connected client via WebSocket.
    
    The message will be forwarded to the bridge-plugin, which then
    forwards it to the local OpenClaw Gateway.
    """
    user_id = request.user_id
    message = request.message
    
    if user_id not in connected_clients:
        raise HTTPException(
            status_code=404,
            detail=f"Client '{user_id}' not connected"
        )
    
    websocket = connected_clients[user_id]
    
    try:
        await websocket.send_json(message)
        logger.info(f"Message sent to {user_id}: {message.get('id', 'no-id')}")
        return {
            "success": True,
            "user_id": user_id,
            "message_id": message.get("id")
        }
    except Exception as e:
        logger.error(f"Failed to send message to {user_id}: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to send message: {str(e)}"
        )


@app.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    user_id: str = Query(..., description="Unique user identifier")
):
    """
    WebSocket endpoint for bridge-plugin connections.
    
    Query Parameters:
        user_id: Unique identifier for this client connection
    """
    await websocket.accept()
    
    # Check if user already connected
    if user_id in connected_clients:
        logger.warning(f"User {user_id} already connected, disconnecting old connection")
        old_ws = connected_clients[user_id]
        try:
            await old_ws.close(code=1008, reason="New connection established")
        except:
            pass
    
    # Register client
    connected_clients[user_id] = websocket
    logger.info(f"Client connected: {user_id} (total: {len(connected_clients)})")
    
    try:
        while True:
            # Receive message from client (bridge-plugin)
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
            except json.JSONDecodeError:
                logger.warning(f"Invalid JSON from {user_id}: {data[:100]}")
                await websocket.send_json({
                    "type": "res",
                    "id": "error",
                    "ok": False,
                    "error": {"code": "INVALID_JSON", "message": "Invalid JSON"}
                })
                continue
            
            # Handle the message
            await handle_message(websocket, user_id, message)
            
    except WebSocketDisconnect:
        logger.info(f"Client disconnected: {user_id}")
    except Exception as e:
        logger.error(f"Error with client {user_id}: {e}")
    finally:
        # Unregister client
        if user_id in connected_clients and connected_clients[user_id] == websocket:
            del connected_clients[user_id]
            logger.info(f"Client unregistered: {user_id} (total: {len(connected_clients)})")


async def handle_message(websocket: WebSocket, user_id: str, message: dict):
    """
    Handle incoming messages from bridge-plugin.
    
    Messages from bridge-plugin are forwarded to local OpenClaw Gateway,
    but in this minimal server, we just log and acknowledge.
    """
    msg_type = message.get("type")
    msg_id = message.get("id", "unknown")
    msg_method = message.get("method")
    
    logger.debug(f"Received from {user_id}: type={msg_type}, id={msg_id}, method={msg_method}")
    
    if msg_type == "req" and msg_method == "connect":
        # Handle connect frame
        logger.info(f"Connect request from {user_id}")
        await websocket.send_json({
            "type": "res",
            "id": msg_id,
            "ok": True,
            "payload": {
                "status": "connected",
                "protocol": 1
            }
        })
    
    elif msg_type == "req":
        # Forward other requests to your application logic
        # In a real implementation, you would forward this to OpenClaw Gateway
        logger.info(f"Request from {user_id}: {msg_method} (id={msg_id})")
        
        # For now, just acknowledge
        # In production, this should be forwarded to the actual Gateway
        await websocket.send_json({
            "type": "res",
            "id": msg_id,
            "ok": False,
            "error": {
                "code": "NOT_IMPLEMENTED",
                "message": "This is a minimal bridge server. Use /send endpoint to push messages."
            }
        })
    
    elif msg_type == "ping":
        # Handle ping
        await websocket.send_text("pong")
    
    else:
        logger.warning(f"Unknown message type from {user_id}: {msg_type}")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
