import socket

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.bind(("0.0.0.0", 5005))
s.listen(1)
print("Listening for image on port 5005...")

conn, addr = s.accept()
print("Connection from:", addr)

with open("received_image.jpg", "wb") as f:
    while True:
        data = conn.recv(1024)
        if not data:
            break
        f.write(data)

print("Image saved as received_image.jpg!")
conn.close()
