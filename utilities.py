from datetime import datetime
import uuid
import platform


def generate_handshake_payload(auth_token: str = None) -> dict:
    """
    Generate a dynamic handshake payload with system metadata.
    
    This function creates a handshake message that establishes an initial 
    communication contract between client and server upon WebSocket connection.
    
    Args:
        auth_token (str, optional): Optional authentication token. Defaults to None.
        
    Returns:
        dict: A handshake payload containing:
            - action: "handshake" (message type)
            - protocol_version: "1.0" (protocol version)
            - client_capabilities: List of supported client features
            - session_id: Unique session identifier
            - timestamp: ISO format timestamp
            - auth_token: Authentication token if provided
    """
    payload = {
        "action": "handshake",
        "protocol_version": "1.0",
        "client_capabilities": [
            "websocket",
            "json_messaging",
            "ping_pong",
            "auto_reconnect",
        ],
        "session_id": str(uuid.uuid4()),
        "timestamp": datetime.now().isoformat() + "Z",
    }
    
    if auth_token:
        payload["auth_token"] = auth_token
    
    return payload


DEFAULT_COMMANDS = [
    {
        "name": "Ping",
        "payload": {
            "action": "ping",
            "timestamp": "2026-03-27T12:00:00Z",
        },
    },
    {
        "name": "Login",
        "payload": {
            "action": "login",
            "username": "demo_user",
            "token": "replace-me",
        },
    },
    {
        "name": "Subscribe",
        "payload": {
            "action": "subscribe",
            "channel": "events",
        },
    },
    {
        "name": "Echo",
        "payload": {
            "action": "echo",
            "message": "hello from tkinter client",
        },
    },
    {
        "name": "HTTP POST sample",
        "payload": {
            "method": "POST",
            "path": "/api/commands",
            "headers": {
                "Content-Type": "application/json",
            },
            "body": {
                "action": "status",
            },
            "timeout": 10,
        },
    },
    {
        "name": "Handshake",
        "payload": generate_handshake_payload(),
    },
]


class AppLogger:
    def __init__(self, callback) -> None:
        self.callback = callback

    def log(self, message: str) -> None:
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.callback(f"[{timestamp}] {message}\n")
