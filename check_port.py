"""Fail clearly when another local application is listening on the ClarifyPath port."""
import socket
import sys

HOST = "127.0.0.1"
PORT = 8765

with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
    sock.settimeout(0.3)
    result = sock.connect_ex((HOST, PORT))

if result == 0:
    print(f"ERROR: {HOST}:{PORT} is already serving another application. Close it or choose a free port.")
    sys.exit(1)

print(f"Port {PORT} is free for ClarifyPath.")
