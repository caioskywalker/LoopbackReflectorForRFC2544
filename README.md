# Refletor L3 em Windows para testes RFC 2544

Refletor de camada 3 em Python, usado como ponta remota em testes RFC 2544 em loopback com o Viavi T-BERD/MTS-5800. Este repositório reúne o script, os relatórios e uma avaliação do desempenho até 100 Mbps com um adaptador USB Gigabit de uso comum.

> [!IMPORTANT]
> Projeto de bancada. Não substitui um segundo testador ou um refletor dedicado e não deve ser usado para certificação de circuitos.

## Resumo dos resultados

- O teste foi feito até 100 Mbps, 10% da capacidade nominal do enlace de 1 Gbps. Mesmo nessa faixa houve descarte de pacotes.
- Com a versão final do script, a perda a 100 Mbps foi de 0,27% em uma execução e de 0% na seguinte. Também houve perda esporádica a 80 e 90 Mbps.
- Na última execução, a perda medida pelo Viavi foi igual ao número de pacotes descartados na interface de rede do Windows, antes da captura pelo script.
- O conjunto serve para verificar conectividade e estimar banda. Não serve para medir perda.

## Sumário

- [Uso](#uso)
- [Funcionamento do refletor](#funcionamento-do-refletor)
- [RFC 2544 em loopback](#rfc-2544-em-loopback)
- [Avaliação do adaptador USB](#avaliação-do-adaptador-usb)
- [Limitações da análise](#limitações-da-análise)
- [Aplicação recomendada](#aplicação-recomendada)
- [Trabalhos futuros](#trabalhos-futuros)
- [Referências](#referências)

## Uso

**Requisitos:** Windows, Python 3, [Npcap](https://npcap.com) e Scapy.

```powershell
py -m pip install scapy
```

Execute em um PowerShell com privilégios de administrador:

```powershell
py refletor_l3_v3.py --iface "Ethernet" --ip 172.31.255.6
```

| Parâmetro | Função |
|---|---|
| `--iface` | Nome da interface no Windows |
| `--ip` | IP de teste, que não deve estar configurado na interface |
| `--buffer` | Buffer de captura em MB (padrão: 16) |
| `--manter-flow-control` | Não altera o Flow Control |
| `--restaurar` | Restaura o Flow Control original e encerra |

**Procedimento:**

1. Inicie o script e aguarde a mensagem "ativo". O enlace cai por alguns segundos enquanto o Flow Control é desativado.
2. No testador, configure um teste L3 IPv4 em modo Terminate, com o IP do refletor como destino.
3. Confira a banda máxima, o tamanho do pacote, a tolerância de perda e a duração.
4. Encerre o script com Ctrl+C para restaurar o Flow Control.

Se o script for interrompido de outra forma, recupere a configuração com:

```powershell
py refletor_l3_v3.py --iface "Ethernet" --restaurar
```

**Restrições:** somente IPv4, sem tag VLAN e sem suporte ao comando automático de *loop up* do Viavi.

## Funcionamento do refletor

O refletor recebe os pacotes IPv4 destinados ao IP de teste, inverte os endereços MAC e IP de origem e destino e os retransmite pela mesma interface. Também responde a ARP e ICMP Echo para esse IP.

```mermaid
sequenceDiagram
    participant V as Viavi (172.31.255.5)
    participant P as Refletor (172.31.255.6)
    V->>P: Pacote de teste
    Note over P: Inversão de MAC e IP
    P->>V: Pacote refletido
```

A inversão não altera os checksums IP, TCP e UDP, o que dispensa o recálculo.

A 100 Mbps (L1), o refletor precisa processar:

| Pacote IP (bytes) | Pacotes por segundo |
|---|---|
| 1500 | 8.127 |
| 1024 | 11.770 |

### Versões do script

| Versão | Arquivo | Alterações |
|---|---|---|
| v1 | `refletor_l3.py` | Implementação inicial com Scapy |
| v2 | `refletor_l3_v2.py` | Desativação do Flow Control durante o teste, com restauração ao encerrar |
| v3 | `refletor_l3_v3.py` | Acesso direto ao Npcap, buffer de captura de 16 MB, prioridade alta e contadores de descarte e de falha de envio |

O Flow Control é desativado porque os pause frames enviados pelo adaptador reduzem a transmissão do testador e podem ocultar perdas.

A v3 elimina a cópia byte a byte feita pelo Scapy na captura. Em rede virtual Linux, com pacotes de 1500 bytes:

| Taxa (pacotes/s) | Perda na v2 | Perda na v3 |
|---|---|---|
| 8.127 | 0% | 0% |
| 30.000 | 33,8% | 0% |
| 80.000 | não testado | 0% |

Esses valores comparam apenas o código e não representam o desempenho em Windows com interface física.

## RFC 2544 em loopback

A RFC 2544 define uma metodologia para avaliar o desempenho de equipamentos de rede em laboratório. Na prática, também é muito usada na ativação de circuitos Ethernet e IP.

No modo loopback, o testador gera o tráfego em uma ponta e um segundo testador, ou um refletor compatível, devolve os pacotes na outra. A medição é feita em um único ponto, comparando o que foi enviado com o que retornou.

| Medição | O que representa |
|---|---|
| Vazão | Maior taxa transmitida sem perda de quadros |
| Latência | Tempo de ida e volta, no caso do loopback |
| Perda de quadros | Percentual perdido em cada carga |
| Back-to-back | Maior rajada suportada sem perda |

Na medição de perda, o teste parte da carga máxima e a reduz em etapas de até 10%, até obter duas medições consecutivas sem perda. O back-to-back não foi executado nesta avaliação.

### Parâmetros que definem o resultado

- **Banda máxima:** deve corresponder à taxa contratada. Verifique se ela está expressa em L1, L2 ou L3.
- **Tamanho do quadro:** quadros menores exigem mais pacotes por segundo.
- **Tolerância de perda:** a RFC define vazão com perda zero.
- **Duração:** a RFC recomenda ao menos 60 segundos por medição. Na busca da vazão, etapas mais curtas são aceitas, exceto na determinação final.
- **J-QuickCheck:** esta verificação prévia do Viavi pode ajustar a banda máxima, que deve ser conferida antes do início.

### Limitações do loopback

- O resultado reúne os dois sentidos do circuito, sem indicar em qual deles ocorreu a perda.
- Em circuitos assimétricos, a vazão é limitada pelo sentido de menor capacidade.
- O refletor faz parte da medição. Se ele descartar pacotes, a perda será atribuída ao circuito.
- O teste ocupa a banda do circuito. A RFC 6815 determina que ele não seja usado em redes em produção e cita a ITU-T Y.1564 entre as alternativas para ativação de serviços Ethernet.

## Avaliação do adaptador USB

### Ambiente

| Item | Descrição |
|---|---|
| Testador | Viavi T-BERD/MTS-5800, software 25.4.1 |
| Adaptador de rede | Realtek USB GbE Family Controller |
| Versão do driver | 10.19.705.2017 |
| Enlace | 1 Gbps, full duplex |
| Topologia | Adaptador conectado diretamente ao testador |
| Software | Windows, Python 3, Scapy e Npcap |

Configuração original do driver:

- **Economia de energia:** Selective Suspend, EEE, Advanced EEE, Ethernet Verde e Idle Power Saving ativados.
- **Flow Control:** ativado para recepção e transmissão.
- **Buffer de recepção:** sem parâmetro para ajuste.

### Condições e vazão

Todas as medições tiveram duração de 5 segundos.

| Teste | Script | Pacote (bytes) | Tolerância de perda | Vazão L1 (Mbps) | Latência RTD (ms) | Pause frames | Relatório |
|:-:|:-:|--:|--:|--:|--:|:-:|:-:|
| 1 | v1 | 1024 | 15% | 31,68 | 1,04 | Sim | [PDF](teste-1-rfc2544.pdf) |
| 2 | v1 | 1024 | 15% | 72,18 | 119,18 | Sim | [PDF](teste-2-rfc2544.pdf) |
| 3 | v1 | 1024 | 15% | 82,91 | 116,83 | Sim | [PDF](teste-3-rfc2544.pdf) |
| 4 | v2 | 1500 | 15% | 90,13 | 0,65 | Não | [PDF](teste-4-rfc2544.pdf) |
| 5 | v3 | 1500 | 0% | 52,91 | 0,30 | Não | [PDF](teste-5-rfc2544.pdf) |
| 6 | v3 | 1500 | 0% | 87,62 | 0,28 | Não | [PDF](teste-6-rfc2544.pdf) |

- **Teste 1:** a banda máxima foi limitada a 31,68 Mbps pelo J-QuickCheck.
- **Testes 5 e 6:** a tolerância passou de 15% para 0%, portanto a vazão não é comparável à dos testes 1 a 4.
- **Teste 6:** a economia de energia do adaptador foi desativada.
- A latência foi medida na vazão obtida em cada teste.

### Perda de quadros por carga

| Carga L1 (Mbps) | Teste 2 | Teste 3 | Teste 4 | Teste 5 | Teste 6 |
|--:|--:|--:|--:|--:|--:|
| 50 | 13,81% | 0% | 0% | n/t | n/t |
| 60 | 0% | 0% | 0,02% | n/t | 0% |
| 70 | 10,87% | 2,32% | 0,13% | 0% | 0% |
| 80 | 37,64% | 11,34% | 0,12% | 0% | 0,42% |
| 90 | 13,20% | 19,07% | 9,21% | 0,85% | 0,28% |
| 100 | n/t | n/t | n/t | 0,27% | 0% |

*n/t: carga não testada.*

Os testes 2 e 3 usaram o mesmo script e indicam variação relevante entre execuções. Entre os testes 3 e 4 mudaram o script e o tamanho do pacote, portanto a melhora não pode ser atribuída a um único fator.

### Localização da perda

Ao final da execução que incluiu o teste 5, a v3 registrou 772.252 pacotes refletidos, sem descartes na captura e sem falhas de envio. A perda informada pelo Viavi, portanto, ocorria fora do script.

No teste 6, o contador de descartes de recepção da interface foi lido a cada segundo:

```powershell
(Get-NetAdapterStatistics -Name "Ethernet").ReceivedDiscardedPackets
```

| Carga L1 (Mbps) | Quadros perdidos (Viavi) | Pacotes descartados (interface) | Interrupção estimada |
|--:|--:|--:|--:|
| 80 | 139 | 139 | 21 ms |
| 90 | 103 | 103 | 14 ms |

A correspondência indica que os pacotes foram descartados na recepção, antes de chegarem ao script.

A perda não acompanhou o aumento da carga: no mesmo teste, não houve descarte a 100 Mbps. Os resultados indicam uma limitação de regularidade na recepção, com pausas curtas no esvaziamento da fila, e não um limite de vazão.

## Limitações da análise

- **Causa não isolada.** Os dados localizam o descarte na recepção da interface, mas não distinguem entre adaptador, driver, barramento USB e atraso do sistema operacional.
- **Segunda interface.** Uma coleta preliminar em outra interface do mesmo computador também registrou descartes. Ainda não há relatório do Viavi correlacionado a ela.
- **Economia de energia.** A vazão sem perda aumentou de 52,91 para 87,62 Mbps após a desativação, mas houve apenas uma execução em cada condição.
- **Duração.** As medições de 5 segundos ficam abaixo dos 60 segundos recomendados pela RFC 2544 e podem não capturar eventos esporádicos.
- **Faixa avaliada.** Cargas acima de 100 Mbps não foram testadas.

## Aplicação recomendada

| Uso | Adequado |
|---|---|
| Verificação de conectividade L3 | Sim |
| Estimativa de banda e latência | Sim, com ressalvas |
| Medição de perda de quadros | Não |
| Certificação de circuito | Não |

Antes de usar o refletor em um circuito, valide-o conectado diretamente ao testador e monitore o contador de descartes durante a medição.

## Trabalhos futuros

- Correlacionar os descartes da segunda interface com o relatório do Viavi.
- Repetir os testes com uma versão atual do driver.
- Executar medições de 60 segundos, com repetição em cada condição.

## Referências

- [RFC 2544: Benchmarking Methodology for Network Interconnect Devices](https://www.rfc-editor.org/rfc/rfc2544)
- [RFC 6815: Applicability Statement for RFC 2544](https://www.rfc-editor.org/rfc/rfc6815)
- [ITU-T Y.1564: Ethernet service activation test methodology](https://www.itu.int/rec/T-REC-Y.1564)

---

Os dados de identificação foram removidos dos relatórios, sem alteração dos resultados. Projeto independente, sem vínculo com a VIAVI Solutions ou a Realtek.
