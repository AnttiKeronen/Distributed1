import socket
import threading
import sys

ENC = "utf-8"

def receiver(sock: socket.socket, stop_event: threading.Event):
    buf = b""  # TCP stream buffering
    try:
        while not stop_event.is_set(): 
            data = sock.recv(4096)  # blocking TCP receive
            if not data: 
                print("\n[Disconnected]")
                return
            buf += data
            while b"\n" in buf:  # newline = message boundary
                line, buf = buf.split(b"\n", 1)
                line = line.decode(ENC, errors="replace").strip()
                if line:
                    print("\r" + formatserverline(line) + "\n> ", end="", flush=True)
    except OSError:
        return
    except Exception:
        print("\n[Receiver stopped]")  #failure handling

def formatserverline(line: str) -> str:
    # protocol response types
    if line.startswith("OK "):
        return f"[OK] {line[3:]}"
    if line.startswith("ERR "):
        return f"[ERR] {line[4:]}"
    if line.startswith("INFO "):
        return f"[*] {line[5:]}"
    if line.startswith("CHMSG "):  # channel message
        parts = line.split(" ", 3)
        if len(parts) == 4:
            _, ch, frm, msg = parts
            return f"[{ch}] {frm}: {msg}"
        return line
    if line.startswith("PMMSG "):  # private message
        parts = line.split(" ", 2)
        if len(parts) == 3:
            _, frm, msg = parts
            return f"[PM] {frm}: {msg}"
        return line
    return line

def sendlines(sock: socket.socket, line: str):
    sock.sendall((line + "\n").encode(ENC))  #ordered send

def main():
    if len(sys.argv) != 3:
        print("Usage: python client.py <server_ip> <port>")
        print("Example: python client.py 127.0.0.1 5000")
        sys.exit(1)
    server_ip = sys.argv[1]
    port = int(sys.argv[2])
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)  # TCP
    sock.connect((server_ip, port))  # persistent connection
    print("[Connected]")
    print("Commands: /nick /join /leave /msg /pm /list /who /quit")
    stop_event = threading.Event()
    recv_thread = threading.Thread(target=receiver, args=(sock, stop_event))
    recv_thread.start()  #thread for async receiving

    def clean_exit():
        stop_event.set()
        try:
            sendlines(sock, "QUIT")  # protocol level exit
        except Exception:
            pass
        try:
            sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            sock.close()
        except Exception:
            pass
        recv_thread.join(timeout=2)
        print("[Bye]")  # soft shutdown
    try:
        while True:
            user = input("> ").strip()
            if not user:
                continue
            # command protocol mapping
            if user.startswith("/nick "):
                sendlines(sock, "NICK " + user[6:].strip())
            elif user.startswith("/join "):
                sendlines(sock, "JOIN " + user[6:].strip())
            elif user.startswith("/leave "):
                sendlines(sock, "LEAVE " + user[7:].strip())
            elif user.startswith("/msg "):
                rest = user[5:].strip()
                parts = rest.split(" ", 1)
                if len(parts) < 2:
                    print("Usage: /msg <channel> <text>")
                    continue
                sendlines(sock, "MSG " + parts[0] + " " + parts[1])
            elif user.startswith("/pm "):
                rest = user[4:].strip()
                parts = rest.split(" ", 1)
                if len(parts) < 2:
                    print("Usage: /pm <nick> <text>")
                    continue
                sendlines(sock, "PM " + parts[0] + " " + parts[1])
            elif user == "/list":
                sendlines(sock, "LIST")
            elif user.startswith("/who "):
                sendlines(sock, "WHO " + user[5:].strip())
            elif user == "/quit":
                clean_exit()
                return
            else:
                print("Unknown command")
    except (KeyboardInterrupt, EOFError):
        clean_exit()  # interrupt handling
if __name__ == "__main__":
    main()
