import socket

PHONE_IP = "10.25.94.56"  # Phone's hotspot gateway IP
PORT = 5005

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.connect((PHONE_IP, PORT))
s.sendall(b"Hello Phone! This is TCP data.")

data = s.recv(1024)
print("Received from phone:", data.decode())
s.close()
