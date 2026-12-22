"""Refletor L3 (troca MAC e IP) para teste com Viavi. Requer Npcap + scapy.
Uso (PowerShell como administrador):
  python refletor_l3_v3.py --iface "Ethernet" --ip 172.31.255.6
O IP de --ip NAO deve estar configurado na placa: o script responde o ARP por ele.
Suporta IPv4 sem tag VLAN.

Flow Control: desabilitado ao iniciar e devolvido ao valor original ao sair (Ctrl+C).
Se a janela for fechada no X ou o PC cair, rode:
  python refletor_l3_v3.py --iface "Ethernet" --restaurar
Para nao mexer no Flow Control: --manter-flow-control
"""
import argparse
import ctypes
import gc
import json
import os
import signal
import subprocess
import sys
import threading
import time

ESTADO = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "flow_control_original.json")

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


def ps(cmd):
    """Executa PowerShell; devolve o texto ou levanta RuntimeError."""
    p = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "$ErrorActionPreference='Stop'; " + cmd],
        capture_output=True, text=True, errors="replace", timeout=60,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or "erro no PowerShell")
    return p.stdout.strip()


def aspas(t):
    return "'" + t.replace("'", "''") + "'"


# '*FlowControl' e o nome padrao no registro: nao depende do idioma do driver
def fc_ler(iface):
    v = ps(f"(Get-NetAdapterAdvancedProperty -Name {aspas(iface)} "
           "-RegistryKeyword '*FlowControl').RegistryValue")
    if not v.isdigit():
        raise RuntimeError("a placa nao expoe a opcao Flow Control")
    return v


def fc_gravar(iface, valor):
    ps(f"Set-NetAdapterAdvancedProperty -Name {aspas(iface)} "
       f"-RegistryKeyword '*FlowControl' -RegistryValue {valor}")
    if fc_ler(iface) != valor:
        raise RuntimeError("o driver nao aceitou o novo valor")


def estado_ler():
    try:
        with open(ESTADO) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def estado_gravar(d):
    if d:
        with open(ESTADO, "w") as f:
            json.dump(d, f)
    elif os.path.exists(ESTADO):
        os.remove(ESTADO)


def fc_desabilitar(iface):
    d = estado_ler()
    atual = fc_ler(iface)
    if iface not in d:
        if atual == "0":
            print("Flow Control ja estava desabilitado; nada a mudar.")
            return
        d[iface] = atual
        estado_gravar(d)  # salva ANTES de alterar
    if atual != "0":
        print("Desabilitando Flow Control (o link cai por alguns segundos)...")
        fc_gravar(iface, "0")
    print(f"Flow Control desabilitado (valor original salvo: {d[iface]}).")


def fc_restaurar(iface):
    d = estado_ler()
    if iface not in d:
        return False
    print("Restaurando Flow Control...")
    try:
        fc_gravar(iface, d[iface])
    except Exception as e:
        print(f"ERRO ao restaurar: {e}\nRode como administrador: "
              f'python refletor_l3_v3.py --iface "{iface}" --restaurar')
        return False
    print(f"Flow Control restaurado (valor {d.pop(iface)}).")
    estado_gravar(d)
    return True


def esperar_link(iface, limite=30):
    fim = time.time() + limite
    while time.time() < fim:
        if ps(f"(Get-NetAdapter -Name {aspas(iface)}).Status") == "Up":
            time.sleep(2)
            return
        time.sleep(1)
    raise RuntimeError("o link nao subiu; confira o cabo e o Viavi")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--iface", default="Ethernet")
    a.add_argument("--ip", default="172.31.255.6")
    a.add_argument("--buffer", type=int, default=16, help="buffer de captura em MB")
    a.add_argument("--restaurar", action="store_true",
                   help="so restaura o Flow Control e sai")
    a.add_argument("--manter-flow-control", action="store_true")
    a = a.parse_args()

    if a.restaurar:
        if not fc_restaurar(a.iface):
            print("Nada foi restaurado.")
        return
    try:
        if not a.manter_flow_control:
            try:
                fc_desabilitar(a.iface)
            except Exception as e:
                print(f"AVISO: Flow Control nao foi desabilitado: {e}")
            esperar_link(a.iface)
        refletir(a)
    except KeyboardInterrupt:
        print("Encerrado.")
    except Exception as e:
        print(f"ERRO: {e}")
    finally:
        # Um segundo Ctrl+C nao pode interromper a restauracao
        signal.signal(signal.SIGINT, signal.SIG_IGN)
        if not a.manter_flow_control:
            fc_restaurar(a.iface)


class Stat(ctypes.Structure):
    # Os tres primeiros campos sao padrao; o resto e folga para o Npcap
    _fields_ = [("recv", ctypes.c_uint), ("drop", ctypes.c_uint),
                ("ifdrop", ctypes.c_uint), ("folga", ctypes.c_uint * 8)]


def prioridade_alta():
    if os.name != "nt":
        return
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetCurrentProcess.restype = ctypes.c_void_p
    k.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    if k.SetPriorityClass(k.GetCurrentProcess(), 0x80):  # HIGH_PRIORITY_CLASS
        print("Prioridade alta: ok")
    else:
        print("AVISO: nao foi possivel subir a prioridade.")
    k.SetThreadExecutionState.argtypes = [ctypes.c_uint]
    k.SetThreadExecutionState(0x80000001)  # impede suspensao durante o teste


def refletir(a):
    import socket
    from scapy.all import conf, get_if_hwaddr, get_if_addr
    if os.name != "nt":
        conf.use_pcap = True
    from scapy.libs import winpcapy as w
    ip = socket.inet_aton(a.ip)
    mac_txt = get_if_hwaddr(a.iface).lower()
    mac = bytes.fromhex(mac_txt.replace(":", ""))
    if get_if_addr(a.iface) == a.ip:
        print("AVISO: esse IP esta configurado no Windows; ele tambem vai responder "
              "(ping duplicado, RST, ICMP unreachable). Use outro IP na placa.")

    prioridade_alta()
    filtro = f"not ether src {mac_txt} and (arp or (ip and dst host {a.ip}))"
    s = conf.L2socket(iface=a.iface, filter=filtro)
    pcap = s.pcap_fd.pcap
    if os.name == "nt":
        if w.pcap_setbuff(pcap, a.buffer * 1024 * 1024) == 0:
            print(f"Buffer de captura: {a.buffer} MB")
        else:
            print("AVISO: buffer maior recusado; usando o padrao.")

    st = Stat()

    def descartes():
        w.pcap_stats(pcap, ctypes.cast(ctypes.byref(st), ctypes.POINTER(w.pcap_stat)))
        return st.drop

    # c[0]=devolvidos  c[1]=bytes L1  c[2]=falhas de envio
    c = [0, 0, 0]
    parar = threading.Event()

    def mostrar():
        # Em thread separada: o console lento nao segura o refletor
        n0 = b0 = f0 = d0 = 0
        t0 = time.perf_counter()
        while not parar.wait(1):
            n, b, f = c
            d = descartes()
            t = time.perf_counter()
            if n != n0 or d != d0 or f != f0:
                print(f"{(n - n0) / (t - t0):8.0f} pps  "
                      f"{(b - b0) * 8 / (t - t0) / 1e6:7.2f} Mbps (L1)  "
                      f"descartes: {d - d0}  falhas envio: {f - f0}")
            n0, b0, f0, d0, t0 = n, b, f, d, t

    sys.setswitchinterval(0.0005)
    gc.collect()
    gc.disable()
    th = threading.Thread(target=mostrar, daemon=True)
    print(f"Refletor L3 v3 ativo em {a.iface} ({a.ip} / {mac_txt}). Ctrl+C para sair.")
    th.start()

    # Chama o Npcap direto: o caminho do Scapy copia cada pacote byte a byte
    prox, enviar, copiar = w.pcap_next_ex, w.pcap_sendpacket, ctypes.string_at
    cab = ctypes.POINTER(w.pcap_pkthdr)()
    dados = ctypes.POINTER(ctypes.c_ubyte)()
    rc, rd = ctypes.byref(cab), ctypes.byref(dados)
    try:
        while True:
            x = prox(pcap, rc, rd)
            if x > 0:
                r = processar(copiar(dados, cab.contents.caplen), mac, ip)
                if r:
                    if enviar(pcap, r, len(r)) == 0:
                        c[0] += 1
                        c[1] += len(r) + 24  # FCS + preambulo + IFG
                    else:
                        c[2] += 1
            elif x < 0:
                raise RuntimeError("a captura parou (placa desconectada?)")
    finally:
        parar.set()
        th.join(3)
        print(f"TOTAL  devolvidos: {c[0]}  descartes na captura: {descartes()}  "
              f"falhas de envio: {c[2]}")
        gc.enable()
        s.close()


if __name__ == "__main__":
    main()
