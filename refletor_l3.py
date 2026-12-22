"""Refletor L3 (troca MAC e IP) para teste com Viavi. Requer Npcap + scapy.
Uso (PowerShell como administrador):
  python refletor_l3.py --iface "Ethernet" --ip 172.31.255.6
O IP de --ip NAO deve estar configurado na placa: o script responde o ARP por ele.
Suporta IPv4 sem tag VLAN.
"""
import argparse
import time

BCAST_BIT = 0x01


def processar(q, mac, ip):
    """Recebe o quadro em bytes; devolve o quadro de resposta ou None."""
    if len(q) < 34 or q[6:12] == mac:
        return None
    tipo = q[12:14]

    # ARP request perguntando pelo nosso IP
    if tipo == b"\x08\x06":
        if len(q) >= 42 and q[20:22] == b"\x00\x01" and q[38:42] == ip:
            r = (q[6:12] + mac + q[12:20] + b"\x00\x02"
                 + mac + ip + q[22:28] + q[28:32])
            return r.ljust(60, b"\x00")
        return None

    # Somente IPv4 unicast para o nosso MAC e o nosso IP
    if tipo != b"\x08\x00" or q[:6] != mac or q[30:34] != ip:
        return None
    if q[26:30] == ip or q[6] & BCAST_BIT:
        return None

    # A troca de enderecos nao altera os checksums IP/UDP/TCP
    r = q[6:12] + mac + q[12:26] + ip + q[26:30] + q[34:]

    # Ping: echo request (8) vira echo reply (0), com ajuste do checksum
    if q[23] == 1:
        p = 14 + (q[14] & 0x0F) * 4
        primeiro = ((q[20] & 0x1F) << 8 | q[21]) == 0
        if primeiro:
            if len(q) < p + 8 or q[p] != 8:
                return None
            c = int.from_bytes(q[p + 2:p + 4], "big") + 0x0800
            c = (c & 0xFFFF) + (c >> 16)
            r = r[:p] + b"\x00" + r[p + 1:p + 2] + c.to_bytes(2, "big") + r[p + 4:]
    return r


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--iface", default="Ethernet")
    a.add_argument("--ip", default="172.31.255.6")
    a = a.parse_args()

    import socket
    from scapy.all import conf, get_if_hwaddr, get_if_addr
    ip = socket.inet_aton(a.ip)
    mac_txt = get_if_hwaddr(a.iface).lower()
    mac = bytes.fromhex(mac_txt.replace(":", ""))
    if get_if_addr(a.iface) == a.ip:
        print("AVISO: esse IP esta configurado no Windows; ele tambem vai responder "
              "(ping duplicado, RST, ICMP unreachable). Use outro IP na placa.")

    filtro = f"not ether src {mac_txt} and (arp or (ip and dst host {a.ip}))"
    s = conf.L2socket(iface=a.iface, filter=filtro)
    print(f"Refletor L3 ativo em {a.iface} ({a.ip} / {mac_txt}). Ctrl+C para sair.")
    n = b = 0
    t0 = time.time()
    try:
        while True:
            q = s.recv_raw()[1]
            if q:
                r = processar(q, mac, ip)
                if r:
                    s.send(r)
                    n += 1
                    b += len(r) + 24  # FCS + preambulo + IFG
            t = time.time()
            if t - t0 >= 1:
                if n:
                    print(f"{n / (t - t0):8.0f} pps  {b * 8 / (t - t0) / 1e6:7.2f} Mbps (L1)")
                n = b = 0
                t0 = t
    except KeyboardInterrupt:
        print("Encerrado.")
    finally:
        s.close()


if __name__ == "__main__":
    main()
