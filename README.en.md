[README.en_github.md](https://github.com/user-attachments/files/36727565/README.en_github.md)
# Windows-based L3 reflector for RFC 2544 testing: evaluating a USB Gigabit adapter

*[Versão em português](README.md)*

A Python L3 reflector that acts as the far end for RFC 2544 tests with the Viavi T-BERD/MTS-5800, and an evaluation of its performance at 100 Mbps using a common USB Gigabit adapter.

## Summary

- With the final version of the script, the setup reflected 100 Mbps without loss in one 5-second trial, but showed sporadic loss at other loads.
- In the trials with loss, the number of lost frames reported by the Viavi matched the number of packets discarded at the Windows network interface, before they were captured by the script.
- The setup is suitable for connectivity checks and bandwidth estimates. It is not suitable for frame loss measurement or circuit certification.

## Test environment

| Item | Description |
|---|---|
| Test set | Viavi T-BERD/MTS-5800, software 25.4.1 |
| Network adapter | Realtek USB GbE Family Controller |
| Driver version | 10.19.705.2017 |
| Link | 1 Gbps, full duplex |
| Topology | Adapter connected directly to the test set |
| Software | Windows, Python 3, Scapy and Npcap |

Driver characteristics relevant to the test:

- **Power saving:** Selective Suspend, EEE, Advanced EEE, Green Ethernet and Idle Power Saving were enabled.
- **Flow control:** enabled for receive and transmit.
- **Receive buffers:** the driver does not expose a setting to adjust them.

## How it works

The reflector receives IPv4 packets addressed to the test IP, swaps the source and destination MAC and IP addresses, and sends them back through the same interface. It also answers ARP and ICMP Echo requests for that IP, which must not be configured in Windows.

```mermaid
sequenceDiagram
    participant V as Viavi (172.31.255.5)
    participant P as Reflector (172.31.255.6)
    V->>P: Test packet
    Note over P: Swap MAC and IP
    P->>V: Reflected packet
```

Swapping the addresses does not change the IP, TCP or UDP checksums, so no recalculation is needed.

At 100 Mbps (L1), the reflector must process 8,127 packets per second with 1500-byte IP packets, or 11,770 with 1024-byte packets.

## Script versions

| Version | File | Changes |
|---|---|---|
| v1 | `refletor_l3.py` | Initial implementation using Scapy |
| v2 | `refletor_l3_v2.py` | Disables flow control during the test and restores it on exit |
| v3 | `refletor_l3_v3.py` | Direct Npcap access, 16 MB capture buffer, high process priority, and counters for capture drops and send failures |

Flow control was disabled because pause frames sent by the adapter slow down the test set and can hide loss.

Version 3 avoids the byte-by-byte copy that Scapy performs on capture. On a Linux virtual network with 1500-byte packets:

| Rate (packets/s) | v2 loss | v3 loss |
|---|---|---|
| 8,127 | 0% | 0% |
| 30,000 | 33.8% | 0% |
| 80,000 | not tested | 0% |

These figures compare the code only. They do not represent performance on Windows with a physical interface.

## Results

All trials lasted 5 seconds.

### Conditions and throughput

| Test | Script | Packet (bytes) | Loss tolerance | L1 throughput (Mbps) | RTD latency (ms) | Pause frames | Report |
|---|---|---|---|---|---|---|---|
| 1 | v1 | 1024 | 15% | 31.68 | 1.04 | Yes | [PDF](teste-1-rfc2544.pdf) |
| 2 | v1 | 1024 | 15% | 72.18 | 119.18 | Yes | [PDF](teste-2-rfc2544.pdf) |
| 3 | v1 | 1024 | 15% | 82.91 | 116.83 | Yes | [PDF](teste-3-rfc2544.pdf) |
| 4 | v2 | 1500 | 15% | 90.13 | 0.65 | No | [PDF](teste-4-rfc2544.pdf) |
| 5 | v3 | 1500 | 0% | 52.91 | 0.30 | No | [PDF](teste-5-rfc2544.pdf) |
| 6 | v3 | 1500 | 0% | 87.62 | 0.28 | No | [PDF](teste-6-rfc2544.pdf) |

Notes:

- In test 1, J-QuickCheck limited the maximum bandwidth to 31.68 Mbps.
- The loss tolerance for the throughput measurement changed from 15% to 0% in test 5. Throughput in tests 1 to 4 is not comparable with tests 5 and 6.
- In test 6, the adapter's power saving features were disabled.
- Latency was measured at the throughput achieved in each test.

### Frame loss by load

| L1 load (Mbps) | Test 2 | Test 3 | Test 4 | Test 5 | Test 6 |
|---|---|---|---|---|---|
| 50 | 13.81% | 0% | 0% | – | – |
| 60 | 0% | 0% | 0.02% | – | 0% |
| 70 | 10.87% | 2.32% | 0.13% | 0% | 0% |
| 80 | 37.64% | 11.34% | 0.12% | 0% | 0.42% |
| 90 | 13.20% | 19.07% | 9.21% | 0.85% | 0.28% |
| 100 | – | – | – | 0.27% | 0% |

Tests 2 and 3 used the same script and show significant variation between runs. Both the script and the packet size changed between tests 3 and 4, so the improvement cannot be attributed to a single factor.

## Locating the loss

At the end of the run that included test 5, v3 reported 772,252 reflected packets, with no capture drops and no send failures. The loss reported by the Viavi was therefore occurring outside the script.

In test 6, the interface's receive discard counter was read every second:

```powershell
(Get-NetAdapterStatistics -Name "Ethernet").ReceivedDiscardedPackets
```

| L1 load (Mbps) | Frames lost (Viavi) | Packets discarded (interface) |
|---|---|---|
| 80 | 139 | 139 |
| 90 | 103 | 103 |

The match indicates that the packets were discarded on receive, before reaching Npcap.

Loss did not increase with load: packets were discarded at 80 and 90 Mbps, but not at 100 Mbps. At the packet rates involved, the discards correspond to interruptions of approximately 14 ms (90 Mbps) and 21 ms (80 Mbps). This is consistent with brief pauses in draining the receive queue rather than with a throughput limit.

## Limitations of the analysis

- **Root cause not isolated.** The data places the discards at the interface's receive stage, but does not distinguish between the adapter, the driver, the USB bus and operating system delays.
- **Second interface.** A preliminary capture on another interface of the same computer also recorded discards. It has not yet been correlated with a Viavi report.
- **Power saving.** Loss-free throughput rose from 52.91 to 87.62 Mbps after power saving was disabled, but each condition was run only once.
- **Duration.** Five-second trials may miss sporadic events.

## Recommended use

| Use | Suitable |
|---|---|
| L3 connectivity check | Yes |
| Bandwidth and latency estimate | Yes, with caveats |
| Frame loss measurement | No |
| Circuit certification | No |

Before using the reflector on a circuit, validate it connected directly to the test set, and monitor the discard counter during the measurement. For certification, use a second test set or a dedicated reflector.

## Usage

Requirements: Windows, Python 3, [Npcap](https://npcap.com) and Scapy.

```powershell
py -m pip install scapy
```

Run in PowerShell as administrator:

```powershell
py refletor_l3_v3.py --iface "Ethernet" --ip 172.31.255.6
```

| Option | Purpose |
|---|---|
| `--iface` | Windows interface name |
| `--ip` | Test IP, which must not be configured on the interface |
| `--buffer` | Capture buffer in MB (default: 16) |
| `--manter-flow-control` | Leaves flow control unchanged |
| `--restaurar` | Restores the original flow control setting and exits |

The script's messages are in Portuguese. The link goes down for a few seconds when flow control is changed, so start the test only after the message containing "ativo" (active) appears. Stop the script with Ctrl+C. If it is interrupted any other way, restore the setting with:
# Windows-based L3 reflector for RFC 2544 testing

*[Versão em português](README.md)*

A Layer 3 reflector written in Python, used as the far end for RFC 2544 loopback tests with the Viavi T-BERD/MTS-5800. This repository contains the script, the test reports, and an evaluation of its performance up to 100 Mbps with a common USB Gigabit adapter.

> [!IMPORTANT]
> This is a bench project. It does not replace a second test set or a dedicated reflector and must not be used for circuit certification.

## Summary of results

- Testing went up to 100 Mbps, 10% of the nominal capacity of the 1 Gbps link. Packets were discarded even within this range.
- With the final version of the script, loss at 100 Mbps was 0.27% in one run and 0% in the next. Sporadic loss also occurred at 80 and 90 Mbps.
- In the last run, the loss measured by the Viavi matched the number of packets discarded at the Windows network interface, before they were captured by the script.
- The setup is suitable for checking connectivity and estimating bandwidth. It is not suitable for measuring loss.

## Contents

- [Usage](#usage)
- [How the reflector works](#how-the-reflector-works)
- [RFC 2544 in loopback mode](#rfc-2544-in-loopback-mode)
- [USB adapter evaluation](#usb-adapter-evaluation)
- [Limitations of the analysis](#limitations-of-the-analysis)
- [Recommended use](#recommended-use)
- [Future work](#future-work)
- [References](#references)

## Usage

**Requirements:** Windows, Python 3, [Npcap](https://npcap.com) and Scapy.

```powershell
py -m pip install scapy
```

Run in PowerShell as administrator:

```powershell
py refletor_l3_v3.py --iface "Ethernet" --ip 172.31.255.6
```

| Option | Purpose |
|---|---|
| `--iface` | Windows interface name |
| `--ip` | Test IP, which must not be configured on the interface |
| `--buffer` | Capture buffer in MB (default: 16) |
| `--manter-flow-control` | Leaves flow control unchanged |
| `--restaurar` | Restores the original flow control setting and exits |

**Procedure:**

1. Start the script and wait for the message containing "ativo" (active). The script's messages are in Portuguese. The link goes down for a few seconds while flow control is being disabled.
2. On the test set, configure an L3 IPv4 test in Terminate mode, with the reflector's IP as the destination.
3. Check the maximum bandwidth, packet size, loss tolerance and duration.
4. Stop the script with Ctrl+C to restore flow control.

If the script is interrupted any other way, restore the setting with:

```powershell
py refletor_l3_v3.py --iface "Ethernet" --restaurar
```

**Restrictions:** IPv4 only, no VLAN tags, and no support for the Viavi automatic loop-up command.

## How the reflector works

The reflector receives IPv4 packets addressed to the test IP, swaps the source and destination MAC and IP addresses, and sends them back through the same interface. It also answers ARP and ICMP Echo requests for that IP.

```mermaid
sequenceDiagram
    participant V as Viavi (172.31.255.5)
    participant P as Reflector (172.31.255.6)
    V->>P: Test packet
    Note over P: Swap MAC and IP
    P->>V: Reflected packet
```

Swapping the addresses does not change the IP, TCP or UDP checksums, so no recalculation is needed.

At 100 Mbps (L1), the reflector must process:

| IP packet (bytes) | Packets per second |
|---|---|
| 1500 | 8,127 |
| 1024 | 11,770 |

### Script versions

| Version | File | Changes |
|---|---|---|
| v1 | `refletor_l3.py` | Initial implementation using Scapy |
| v2 | `refletor_l3_v2.py` | Disables flow control during the test and restores it on exit |
| v3 | `refletor_l3_v3.py` | Direct Npcap access, 16 MB capture buffer, high process priority, and counters for capture drops and send failures |

Flow control is disabled because pause frames sent by the adapter slow down the test set and can hide loss.

Version 3 avoids the byte-by-byte copy that Scapy performs on capture. On a Linux virtual network with 1500-byte packets:

| Rate (packets/s) | v2 loss | v3 loss |
|---|---|---|
| 8,127 | 0% | 0% |
| 30,000 | 33.8% | 0% |
| 80,000 | not tested | 0% |

These figures compare the code only. They do not represent performance on Windows with a physical interface.

## RFC 2544 in loopback mode

RFC 2544 defines a methodology for benchmarking network devices in a laboratory. In practice, it is also widely used to turn up Ethernet and IP circuits.

In loopback mode, the test set generates traffic at one end, and a second test set or a compatible reflector returns the packets at the other. Measurement takes place at a single point, by comparing what was sent with what came back.

| Measurement | What it represents |
|---|---|
| Throughput | Highest rate transmitted without frame loss |
| Latency | Round-trip time, in the case of loopback |
| Frame loss | Percentage lost at each load |
| Back-to-back | Longest burst handled without loss |

The frame loss test starts at the maximum load and steps down by no more than 10% at a time, until two consecutive trials show no loss. The back-to-back test was not run in this evaluation.

### Parameters that define the result

- **Maximum bandwidth:** should match the contracted rate. Check whether it is expressed at L1, L2 or L3.
- **Frame size:** smaller frames require more packets per second.
- **Loss tolerance:** the RFC defines throughput as having zero loss.
- **Duration:** the RFC recommends at least 60 seconds per trial. Shorter trials are accepted while searching for the throughput, but not for the final determination.
- **J-QuickCheck:** this Viavi pre-check can change the maximum bandwidth, which should be verified before starting.

### Limitations of loopback

- The result combines both directions of the circuit and does not show in which one the loss occurred.
- On asymmetric circuits, throughput is limited by the slower direction.
- The reflector is part of the measurement. If it discards packets, the loss will be attributed to the circuit.
- The test consumes the circuit's bandwidth. RFC 6815 states that it must not be used on production networks, and lists ITU-T Y.1564 among the alternatives for Ethernet service activation.

## USB adapter evaluation

### Environment

| Item | Description |
|---|---|
| Test set | Viavi T-BERD/MTS-5800, software 25.4.1 |
| Network adapter | Realtek USB GbE Family Controller |
| Driver version | 10.19.705.2017 |
| Link | 1 Gbps, full duplex |
| Topology | Adapter connected directly to the test set |
| Software | Windows, Python 3, Scapy and Npcap |

Original driver configuration:

- **Power saving:** Selective Suspend, EEE, Advanced EEE, Green Ethernet and Idle Power Saving enabled.
- **Flow control:** enabled for receive and transmit.
- **Receive buffers:** no setting available to adjust them.

### Conditions and throughput

All trials lasted 5 seconds.

| Test | Script | Packet (bytes) | Loss tolerance | L1 throughput (Mbps) | RTD latency (ms) | Pause frames | Report |
|:-:|:-:|--:|--:|--:|--:|:-:|:-:|
| 1 | v1 | 1024 | 15% | 31.68 | 1.04 | Yes | [PDF](teste-1-rfc2544.pdf) |
| 2 | v1 | 1024 | 15% | 72.18 | 119.18 | Yes | [PDF](teste-2-rfc2544.pdf) |
| 3 | v1 | 1024 | 15% | 82.91 | 116.83 | Yes | [PDF](teste-3-rfc2544.pdf) |
| 4 | v2 | 1500 | 15% | 90.13 | 0.65 | No | [PDF](teste-4-rfc2544.pdf) |
| 5 | v3 | 1500 | 0% | 52.91 | 0.30 | No | [PDF](teste-5-rfc2544.pdf) |
| 6 | v3 | 1500 | 0% | 87.62 | 0.28 | No | [PDF](teste-6-rfc2544.pdf) |

- **Test 1:** J-QuickCheck limited the maximum bandwidth to 31.68 Mbps.
- **Tests 5 and 6:** the loss tolerance changed from 15% to 0%, so throughput is not comparable with tests 1 to 4.
- **Test 6:** the adapter's power saving features were disabled.
- Latency was measured at the throughput achieved in each test.

### Frame loss by load

| L1 load (Mbps) | Test 2 | Test 3 | Test 4 | Test 5 | Test 6 |
|--:|--:|--:|--:|--:|--:|
| 50 | 13.81% | 0% | 0% | n/t | n/t |
| 60 | 0% | 0% | 0.02% | n/t | 0% |
| 70 | 10.87% | 2.32% | 0.13% | 0% | 0% |
| 80 | 37.64% | 11.34% | 0.12% | 0% | 0.42% |
| 90 | 13.20% | 19.07% | 9.21% | 0.85% | 0.28% |
| 100 | n/t | n/t | n/t | 0.27% | 0% |

*n/t: load not tested.*

Tests 2 and 3 used the same script and show significant variation between runs. Both the script and the packet size changed between tests 3 and 4, so the improvement cannot be attributed to a single factor.

### Locating the loss

At the end of the run that included test 5, v3 reported 772,252 reflected packets, with no capture drops and no send failures. The loss reported by the Viavi was therefore occurring outside the script.

In test 6, the interface's receive discard counter was read every second:

```powershell
(Get-NetAdapterStatistics -Name "Ethernet").ReceivedDiscardedPackets
```

| L1 load (Mbps) | Frames lost (Viavi) | Packets discarded (interface) | Estimated interruption |
|--:|--:|--:|--:|
| 80 | 139 | 139 | 21 ms |
| 90 | 103 | 103 | 14 ms |

The match indicates that the packets were discarded on receive, before reaching the script.

Loss did not increase with load: in the same test, no packets were discarded at 100 Mbps. The results point to inconsistent receive performance, with brief pauses in draining the queue, rather than a throughput limit.

## Limitations of the analysis

- **Root cause not isolated.** The data places the discards at the interface's receive stage, but does not distinguish between the adapter, the driver, the USB bus and operating system delays.
- **Second interface.** A preliminary capture on another interface of the same computer also recorded discards. It has not yet been correlated with a Viavi report.
- **Power saving.** Loss-free throughput rose from 52.91 to 87.62 Mbps after power saving was disabled, but each condition was run only once.
- **Duration.** The 5-second trials are shorter than the 60 seconds recommended by RFC 2544 and may miss sporadic events.
- **Range tested.** Loads above 100 Mbps were not tested.

## Recommended use

| Use | Suitable |
|---|---|
| L3 connectivity check | Yes |
| Bandwidth and latency estimate | Yes, with caveats |
| Frame loss measurement | No |
| Circuit certification | No |

Before using the reflector on a circuit, validate it connected directly to the test set, and monitor the discard counter during the measurement.

## Future work

- Correlate the discards on the second interface with a Viavi report.
- Repeat the tests with a current driver version.
- Run 60-second trials, with repetitions for each condition.

## References

- [RFC 2544: Benchmarking Methodology for Network Interconnect Devices](https://www.rfc-editor.org/rfc/rfc2544)
- [RFC 6815: Applicability Statement for RFC 2544](https://www.rfc-editor.org/rfc/rfc6815)
- [ITU-T Y.1564: Ethernet service activation test methodology](https://www.itu.int/rec/T-REC-Y.1564)

---

Identifying data was removed from the reports; the results were not altered. This is an independent project, not affiliated with VIAVI Solutions or Realtek.

```powershell
py refletor_l3_v3.py --iface "Ethernet" --restaurar
```

Restrictions: IPv4 only, no VLAN tags, and no support for the Viavi automatic loop-up command.

## Future work

- Correlate the discards on the second interface with a Viavi report.
- Repeat the tests with a current driver version.
- Run 30-second trials, with repetitions for each condition.

---

Identifying data was removed from the reports; the results were not altered. This is an independent project, not affiliated with VIAVI Solutions or Realtek.
