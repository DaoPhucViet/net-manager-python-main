"""
Socket Package - Game Cafe Manager realtime channel.

Hosts both the legacy TCP ``SocketServer`` (still used by the existing
dashboard wiring) and the new Socket.IO + aiohttp ``RealtimeServer``
introduced by task 5.1 of the game-cafe-system-revamp spec.
"""
from .server import RealtimeServer, SocketServer
from .client_handler import ClientHandler
from .message_handler import MessageHandler
from .protocol import MessageProtocol, MessageType, ClientActions, ServerActions

__all__ = [
    'RealtimeServer',
    'SocketServer',
    'ClientHandler',
    'MessageHandler',
    'MessageProtocol',
    'MessageType',
    'ClientActions',
    'ServerActions',
]
