#!/usr/bin/env python3
"""Telnet-to-Axiom bridge.

Accepts raw TCP (telnet) connections and forwards each line to the
hlucas/telnet-hello Axiom package's HandleLine node over the `axiom dev`
HTTP bridge (or a compiled flow endpoint via --url). Axiom nodes speak
HTTP, not TCP, so this shim owns the socket lifecycle; all reply logic
lives in the node.

Usage:
  python3 telnet_bridge.py [--port 2323] [--url http://localhost:8083/nodes/HandleLine]

Then from another shell:  telnet localhost 2323
"""

import argparse
import json
import socket
import socketserver
import urllib.request
import uuid

NODE_URL = "http://localhost:8083/nodes/HandleLine"

# Telnet IAC (0xFF) starts a 2-3 byte option negotiation; strip so
# negotiating clients (BSD telnet) don't leak control bytes into lines.
IAC = 0xFF


def strip_telnet_negotiation(data: bytes) -> bytes:
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == IAC and i + 1 < len(data):
            cmd = data[i + 1]
            if cmd in (251, 252, 253, 254):  # WILL/WONT/DO/DONT take an option byte
                i += 3
            elif cmd == 250:  # SB: subnegotiation, swallow through IAC SE
                end = data.find(bytes([IAC, 240]), i + 2)
                i = len(data) if end == -1 else end + 2
            else:
                i += 2
        elif b == 0:  # telnet encodes bare CR as "CR NUL" — drop the NUL
            i += 1
        else:
            out.append(b)
            i += 1
    return bytes(out)


def invoke_node(url: str, session_id: str, line: str, event: str) -> dict:
    payload = json.dumps(
        {"session_id": session_id, "line": line, "event": event}
    ).encode()
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


class TelnetHandler(socketserver.StreamRequestHandler):
    def send_reply(self, resp: dict) -> bool:
        """Write the node's reply to the socket. Returns False to close."""
        reply = resp.get("reply", "")
        if reply:
            self.wfile.write(reply.encode() + b"\r\n")
        return not resp.get("close", False)

    def handle(self):
        session_id = str(uuid.uuid4())[:8]
        url = self.server.node_url
        print(f"[{session_id}] connected from {self.client_address[0]}")
        try:
            if not self.send_reply(invoke_node(url, session_id, "", "connect")):
                return
            buffer = b""
            while True:
                data = self.request.recv(1024)
                if not data:
                    invoke_node(url, session_id, "", "disconnect")
                    break
                buffer += strip_telnet_negotiation(data)
                while b"\n" in buffer:
                    raw, buffer = buffer.split(b"\n", 1)
                    line = raw.strip(b"\r").decode("utf-8", errors="replace")
                    if not self.send_reply(invoke_node(url, session_id, line, "line")):
                        return
        except (ConnectionResetError, BrokenPipeError):
            pass
        finally:
            print(f"[{session_id}] closed")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True

    def __init__(self, addr, handler, node_url):
        self.node_url = node_url
        super().__init__(addr, handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=2323)
    parser.add_argument("--url", default=NODE_URL)
    args = parser.parse_args()
    with Server(("127.0.0.1", args.port), TelnetHandler, args.url) as srv:
        print(f"telnet bridge listening on 127.0.0.1:{args.port} -> {args.url}")
        srv.serve_forever()


if __name__ == "__main__":
    main()
