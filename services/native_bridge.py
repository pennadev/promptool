from __future__ import annotations

import json
from typing import Callable, Dict, Optional

from PySide6.QtCore import QObject, QByteArray, Signal
from PySide6.QtNetwork import QHostAddress, QTcpServer, QTcpSocket


class NativeBridgeServer(QObject):
    """
    Minimal TCP server used by the Native Messaging host to relay messages
    between the Chrome extension and this app. Messages are JSON, delimited
    by a single "\n" (LF). This is local-only: binds to 127.0.0.1.
    """

    client_connected = Signal()
    client_disconnected = Signal()
    message_received = Signal(dict)

    def __init__(self, port: int = 32289, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._server = QTcpServer(self)
        self._server.newConnection.connect(self._on_new_connection)
        self._sockets: list[QTcpSocket] = []
        self._buffers: Dict[QTcpSocket, bytearray] = {}
        self._port = port

    def start(self) -> bool:
        # Bind loopback only
        ok = self._server.listen(QHostAddress.LocalHost, self._port)
        return ok

    def listening_port(self) -> int:
        return self._server.serverPort()

    def has_clients(self) -> bool:
        return len(self._sockets) > 0

    def stop(self):
        for sock in list(self._sockets):
            try:
                sock.disconnectFromHost()
            except Exception:
                pass
        self._server.close()

    def broadcast(self, payload: dict):
        data = (json.dumps(payload) + "\n").encode("utf-8")
        for sock in list(self._sockets):
            if sock.state() == QTcpSocket.ConnectedState:
                sock.write(data)
                sock.flush()

    # Internals
    def _on_new_connection(self):
        while self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            self._sockets.append(sock)
            self._buffers[sock] = bytearray()
            sock.readyRead.connect(lambda s=sock: self._on_ready_read(s))
            sock.disconnected.connect(lambda s=sock: self._on_disconnected(s))
            self.client_connected.emit()

    def _on_disconnected(self, sock: QTcpSocket):
        try:
            self._sockets.remove(sock)
        except ValueError:
            pass
        self._buffers.pop(sock, None)
        self.client_disconnected.emit()
        sock.deleteLater()

    def _on_ready_read(self, sock: QTcpSocket):
        buf = self._buffers.get(sock)
        if buf is None:
            return
        while sock.bytesAvailable():
            chunk: QByteArray = sock.read(4096)
            buf.extend(bytes(chunk))
            # Process newline-delimited frames
            while True:
                nl = buf.find(b"\n")
                if nl == -1:
                    break
                frame = buf[:nl]
                del buf[: nl + 1]
                if not frame:
                    continue
                try:
                    obj = json.loads(frame.decode("utf-8"))
                    if isinstance(obj, dict):
                        self.message_received.emit(obj)
                except Exception:
                    # Ignore invalid frames
                    pass

