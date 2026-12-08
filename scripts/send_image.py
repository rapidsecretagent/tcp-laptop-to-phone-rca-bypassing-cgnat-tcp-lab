import socket

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.connect(("10.25.94.56", 5005))

with open("send_image.jpg", "rb") as f:
    data = f.read(1024)
    while data:
        s.sendall(data)
        data = f.read(1024)

print("Image sent successfully!")
s.close()
