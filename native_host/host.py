#!/usr/bin/env python3
"""
Chrome Native Messaging host that bridges messages to the desktop app over
localhost TCP. It reads length-prefixed JSON from stdin (Chrome), forwards
newline-delimited JSON to the app (127.0.0.1:32289), and relays responses
back to Chrome with the Native Messaging framing.

This is a minimal relay for M1. Production should add auth and a dynamic port.
"""
from __future__ import annotations

import json
import os
import select
import socket
import struct
import sys


APP_HOST = os.environ.get("LLMPB_BRIDGE_HOST", "127.0.0.1")
APP_PORT = int(os.environ.get("LLMPB_BRIDGE_PORT", "32289"))


def read_native_message() -> dict | None:
    header = sys.stdin.buffer.read(4)
    if len(header) == 0:
        return None  # EOF
    if len(header) < 4:
        raise EOFError("Incomplete header from Chrome")
    (length,) = struct.unpack("I", header)
    if length == 0:
        return {}
    data = sys.stdin.buffer.read(length)
    if len(data) < length:
        raise EOFError("Incomplete message from Chrome")
    try:
        return json.loads(data.decode("utf-8"))
    except Exception:
        return {}


def write_native_message(obj: dict):
    data = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("I", len(data)))
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def main():
    # Connect to the desktop app bridge
    sock = socket.create_connection((APP_HOST, APP_PORT), timeout=2.0)
    sock.setblocking(False)
    buf = bytearray()

    # Send initial handshake to app
    sock.sendall((json.dumps({"type": "HANDSHAKE", "source": "native_host"}) + "\n").encode("utf-8"))

    # Main relay loop
    while True:
        rlist = [sock, sys.stdin]
        readable, _, _ = select.select(rlist, [], [], 0.25)
        for r in readable:
            if r is sock:
                try:
                    data = sock.recv(65536)
                except BlockingIOError:
                    data = b""
                if not data:
                    return  # socket closed
                # Accumulate and process newline-delimited JSON frames
                buf.extend(data)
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
                      write_native_message(obj)
                  except Exception:
                      # ignore invalid/incomplete frames
                      pass
            elif r is sys.stdin:
                msg = read_native_message()
                if msg is None:
                    return  # stdin closed
                # Forward to app as JSON line
                try:
                    sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
                except BrokenPipeError:
                    return


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        # Attempt to report error back to Chrome
        try:
            write_native_message({"type": "ERROR", "error": str(e)})
        except Exception:
            pass
