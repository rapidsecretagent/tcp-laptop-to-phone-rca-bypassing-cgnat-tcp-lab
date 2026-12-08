import socket

HOST = "0.0.0.0"  # Listen on all interfaces (including hotspot LAN)
PORT = 5005       # Arbitrary unused registered port (1024-49151)

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.bind((HOST, PORT))
s.listen(1)
print(f"Listening on port {PORT}...")

conn, addr = s.accept()
print("Connection from:", addr)

while True:
    data = conn.recv(1024)
    if not data:
        break
    print("Received:", data.decode())
    conn.sendall(b"ACK")

conn.close()
print("Connection closed.")
