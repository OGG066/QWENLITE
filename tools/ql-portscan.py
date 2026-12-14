#!/usr/bin/env python3
# ql-portscan — simple TCP connect scanner (stdlib only, no admin needed).
# Scans common service ports of one host in the user's own authorized network.
#   ql-portscan <ip> [--full]
import socket, sys, threading

DEFAULT_PORTS = [21, 22, 23, 25, 53, 80, 110, 111, 135, 139, 143, 443, 445, 993,
                 995, 1433, 1723, 3306, 3389, 5432, 5900, 6379, 8080, 8443, 9200, 27017]

def scan(ip, ports, timeout=1.0):
    open_ports = []
    lock = threading.Lock()
    def probe(p):
        try:
            with socket.create_connection((ip, p), timeout=timeout):
                with lock: open_ports.append(p)
        except Exception:
            pass
    threads = []
    for p in ports:
        t = threading.Thread(target=probe, args=(p,), daemon=True)
        threads.append(t); t.start()
        if len(threads) >= 200:
            for t in threads: t.join(2)
            threads = []
    for t in threads: t.join(3)
    return sorted(open_ports)

def main():
    args = [a for a in sys.argv[1:] if a]
    if not args or args[0] in ("-h", "--help"):
        print("Kullanim: ql-portscan <ip> [--full]   (yalnizca KENDI agindaki hedefler icin)")
        sys.exit(0)
    ip = args[0]
    ports = range(1, 1025) if "--full" in args else DEFAULT_PORTS
    res = scan(ip, ports)
    if not res:
        print(f"[{ip}] acik port yok ({len(list(ports))} port tarandi)")
    else:
        print(f"[{ip}] acik portlar: " + ", ".join(f"{p}/tcp" for p in res))

if __name__ == "__main__":
    main()
