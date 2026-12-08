# 📡 Sending Your First Raw TCP Packet from Laptop to Phone (Especially When Public Wi-Fi Blocks You)

When you are at home on your own private router, sending a packet between your laptop and phone is effortless—both devices sit on a flat, unrestricted local network (like `192.168.1.0/24`) where devices can freely discover and talk to each other. 

In the real world—on university campuses, café Wi-Fi, or mobile data—things break immediately. Public networks actively block device-to-device traffic for security, and mobile carriers isolate phones behind layers of network translation.

This is a complete, step-by-step **Root Cause Analysis (RCA)** and hands-on lab log of how I went from failing basic `ping` tests on a public `/17` university network to bypassing Carrier-Grade NAT (CGNAT) and transmitting real text and binary image payloads over raw TCP sockets between a Windows 11 laptop and an Android phone.

---

## 📂 Repository Structure

```text
├── README.md                  # Full Root Cause Analysis (RCA) & step-by-step walkthrough
├── assets/                    # Lab screenshots (Android Status, PowerShell, Termux)
│   ├── 01_phone_cgnat_status.jpeg
│   ├── 02_tracert_cgnat_timeout.png
│   ├── 03_ipconfig_hotspot_gateway.png
│   ├── 04_termux_python_install.jpeg
│   ├── 05_phone_server_listening.jpeg
│   └── 06_laptop_client_ack.png
└── scripts/                   # Ready-to-run Python TCP socket scripts
    ├── phone_server.py        # Text TCP listener (Termux / Android)
    ├── laptop_client.py       # Text TCP sender (Windows / Laptop)
    ├── receive_image.py       # Binary image TCP receiver (Termux / Android)
    └── send_image.py          # Binary image TCP sender (Windows / Laptop)
```

---

## 🎯 Core Concepts Discovered Along the Way

* **Home Wi-Fi vs. Public Wi-Fi:** At home, your router acts as a standard switch/AP on the LAN, letting your laptop and phone exchange packets directly. On public networks, administrators enable security rules that isolate every user from their neighbors.
* **Router vs. Gateway:** A **router** is the physical or virtual device forwarding packets between networks. A **gateway** is the logical exit interface (IP address) your device uses to leave its local subnet.
* **Same Subnet vs. Different Subnet:** Your OS performs a bitwise `AND` between its IP and subnet mask (`IP & Mask == Target_IP & Mask`). If they match, traffic goes directly at Layer 2 via ARP and MAC addresses—bypassing the gateway completely.
* **ICMP vs. TCP:** `ping` (ICMP Echo) is handled automatically by the OS kernel without needing an open app. **TCP** is connection-oriented (3-way handshake: `SYN` → `SYN-ACK` → `ACK`) and will fail immediately unless an application is actively listening on the target port.

---

## 🛠️ Phase-by-Phase Root Cause Analysis (RCA)

### Problem 1: Same Subnet on Public Wi-Fi, Yet `Destination host unreachable`
**Setup:** Both my Windows laptop (`172.20.97.23`) and Android phone (`172.20.107.183`) were connected to the same public Wi-Fi network with subnet mask `255.255.128.0` (`/17`).

**Subnet Math Verification:**
A `/17` mask (`11111111.11111111.10000000.00000000`) splits `172.20.x.x` into two blocks of 32,768 addresses:
* **Subnet 1:** `172.20.0.0` – `172.20.127.255` (Gateway: `172.20.0.1`)
* **Subnet 2:** `172.20.128.0` – `172.20.255.255`

Because both `97` and `107` fall below `128`, both devices were inside `172.20.0.0/17` and—just like on a home network—should have communicated directly without the router.

**Commands Executed:**
```powershell
ping 172.20.107.183
tracert 172.20.107.183
arp -a | findstr 172.20.107.183
```

**Symptoms:**
* `ping` returned `Reply from 172.20.97.23: Destination host unreachable.`
* `tracert` stopped at Hop 1 (my own laptop's IP).
* `arp -a` returned **no entry** for the phone's IP.

**Root Cause:** **AP / Client Isolation.** Public and institutional Wi-Fi access points block Layer 2 client-to-client frames and ARP broadcasts for security. Even though both devices shared a subnet, the Access Point dropped every frame addressed from one client to another. Even manually knowing the phone's MAC address cannot bypass hardware-enforced AP isolation.

---

### Problem 2: Reaching the Phone Over Cellular Data (`Request timed out`)
**Setup:** Disconnected the phone from Wi-Fi and switched to 4G/5G cellular data to test reaching it across separate networks.
* **Phone Internal Cellular IP (from Android Status settings):** `100.96.96.156` (inside `100.64.0.0/10`, the reserved CGNAT block)

![Android Status Screen showing CGNAT IP](assets/01_phone_cgnat_status.jpeg)

**Commands Executed:**
```powershell
tracert 100.96.96.156
```

**Symptoms:**
* `tracert 100.96.96.156` traced 3 hops into the carrier network (`100.68.191.254`) before hitting `* * * Request timed out` from hop 4 all the way to hop 30.
* Similarly, pinging or tracing the carrier's public NAT IP gets dropped at the carrier's edge.

![Traceroute timing out at CGNAT boundary](assets/02_tracert_cgnat_timeout.png)

**Root Cause:** **Carrier-Grade NAT (CGNAT).** Mobile carriers assign internal `100.64.0.0/10` addresses to phones and share a single public IPv4 address across hundreds of subscribers using port translation. When your phone browses the web, it creates an outbound state entry in the carrier's NAT table so replies can return. Unsolicited inbound packets from the outside have no matching NAT table entry and are dropped.

---

### Problem 3: Creating Our Own Private Local Network via Mobile Hotspot
**Solution:** Enabled the phone's Mobile Hotspot and connected the Windows laptop to it, effectively recreating the unrestricted environment of a home router on the go.

In hotspot mode, the phone acts as a dual-homed mini-router:
* **WAN Interface (Cellular):** `100.96.96.156` → Carrier CGNAT → Internet
* **LAN Interface (Hotspot Gateway):** `10.25.94.56` → Laptop (`10.25.94.155`, Subnet Mask `255.255.255.0`)

**Verification Commands:**
```powershell
ipconfig
ping 10.25.94.56
tracert 10.25.94.56
arp -a
```

**Result:**
* `ipconfig` confirmed the laptop received `10.25.94.155` with Default Gateway `10.25.94.56`.
* `ping` and `tracert` reached `10.25.94.56` in **1 single hop** with `2ms`–`3ms` latency.
* `arp -a` resolved `10.25.94.56` to the phone's dynamic hotspot MAC address (which immediately cleared when disconnecting the hotspot, proving the gateway IP belonged directly to the phone's local interface).

---

### Problem 4: ICMP Succeeded, But TCP Failed (`TcpTestSucceeded : False`)
**Commands Executed:**
```powershell
Test-NetConnection 10.25.94.56
Test-NetConnection -ComputerName 10.25.94.56 -Port 5005
```

**Symptoms:**
* Without `-Port`, `Test-NetConnection` sends an ICMP Echo Request (`PingSucceeded : True`).
* With `-Port 5005`, it returned `WARNING: TCP connect to (10.25.94.56 : 5005) failed` and `TcpTestSucceeded : False`.

![ipconfig and failed TCP port test](assets/03_ipconfig_hotspot_gateway.png)

**Root Cause:** No service was listening on port `5005` on the phone. Unlike ICMP, TCP requires a listening socket (`bind` + `listen`) on a non-privileged port (`1024–65535`) to complete the 3-way handshake.

---

### Problem 5: Shell Syntax Errors & `WinError 10054` (Connection Reset)
While setting up the Python TCP listener in **Termux** on Android, two execution pitfalls occurred:
1. **Pasting Python into Bash:** Running `import socket` directly in the Termux shell triggered `The program import is not installed` / `bash: syntax error`. Python code must be executed inside a `.py` file or the `>>>` Python REPL.
2. **`ConnectionResetError: [WinError 10054]`:** Pasting a multi-line `while True:` loop line-by-line into an interactive Python shell caused premature execution and closed the socket before the laptop called `recv(1024)`.

**Solution:** Save the server code into a standalone `.py` script file (`phone_server.py`) and always start the server **before** running the client script on the laptop.

---

## 💻 Working Code: Raw TCP Text & Image Transfer

### 1. Text Message Round-Trip (`ACK` Verification)

#### 📱 Phone Side ([`scripts/phone_server.py`](scripts/phone_server.py) in Termux)
First, install Python in Termux:
```bash
pkg update -y && pkg install python
```

![Installing Python in Termux](assets/04_termux_python_install.jpeg)

Run the server (`python scripts/phone_server.py`):
```python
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
```

#### 💻 Laptop Side ([`scripts/laptop_client.py`](scripts/laptop_client.py) in PowerShell / Notepad / VS Code)
```python
import socket

PHONE_IP = "10.25.94.56"  # Phone's hotspot gateway IP
PORT = 5005

s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.connect((PHONE_IP, PORT))
s.sendall(b"Hello Phone! This is TCP data.")

data = s.recv(1024)
print("Received from phone:", data.decode())
s.close()
```

**Verified Output:**
* **Phone (Termux):** `Connection from ('10.25.94.155', 58183)` → `Received: Hello Phone! This is TCP data.`
* **Laptop (PowerShell):** `TcpTestSucceeded : True` and `Received from phone: ACK`

| Phone Server (`Termux`) | Laptop Client (`PowerShell`) |
| :---: | :---: |
| ![Phone receiving TCP data](assets/05_phone_server_listening.jpeg) | ![Laptop sending TCP data and receiving ACK](assets/06_laptop_client_ack.png) |

---

### 2. Sending a Binary File (Image Transfer Over TCP)

Once raw text packets work, sending an image is identical—just open the file in binary mode (`"rb"` / `"wb"`) and stream it in `1024`-byte chunks.

#### 📱 Phone Side ([`scripts/receive_image.py`](scripts/receive_image.py))
```python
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
```

#### 💻 Laptop Side ([`scripts/send_image.py`](scripts/send_image.py))
```python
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
```

---

## 🌐 What If Your Phone Is Far Away? (Future Experiment)
A mobile hotspot works great when your laptop and phone are in the same room. However, if your phone is miles away on cellular data and your laptop is on a separate Wi-Fi network—or when both devices are connected to a free public network with client isolation—you cannot use a local hotspot, and CGNAT or AP isolation will still block direct connections.

To send raw TCP packets across completely separate networks at a distance (or across isolated public networks), the next step is creating an encrypted overlay tunnel using:

* **Mesh VPNs (e.g., Tailscale or ZeroTier):** Installs on both your laptop and phone, giving each device a private virtual IP (like `100.x.y.z`) that punches straight through CGNAT and public firewalls peer-to-peer.
* **Reverse Tunnels (e.g., ngrok):** Exposes a local port on your phone (`localhost:5005`) to a public TCP endpoint routed securely through an outbound connection.

*(Testing raw sockets over Tailscale/ngrok across separate or isolated public networks is a lab for another day!)*

---

## 💡 Key Takeaways for Anyone Learning Networking
1. **Home Wi-Fi spoils you:** At home, devices on the same subnet talk freely. On public Wi-Fi, **AP/Client Isolation** blocks Layer 2 ARP and direct frames even when IPs share the exact same subnet.
2. **A cellular IP isn't directly reachable:** Carriers use **CGNAT** (`100.64.0.0/10`) to share public IPv4 addresses, dropping unsolicited inbound packets unless you create a local hotspot or use a mesh VPN/tunnel.
3. **Never paste multi-line loops into an interactive REPL** when testing network sockets—use `.py` files so socket lifecycles don't close prematurely.
