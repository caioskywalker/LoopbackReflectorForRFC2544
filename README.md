#TESTE RFC 2544 EM LOOPBACK COM O VIAVI T-BERD/MTS-5800

A RFC 2544 define uma metodologia para avaliar o desempenho de equipamentos de rede. Embora tenha sido criada para laboratório, é amplamente usada na ativação de circuitos Ethernet e IP.


#COMO FUNCIONA O LOOPBACK:

O testador gera o tráfego em uma ponta do circuito. Na outra, um segundo testador ou um refletor compatível devolve os pacotes. Em um teste de camada 3, o refletor inverte os endereços MAC e IP de origem e destino.
Com um único ponto de medição, o testador compara o que enviou com o que recebeu.


#O QUE É MEDIDO
• Vazão: maior taxa transmitida sem perda de quadros
• Latência: tempo de ida e volta, no caso do loopback
• Perda de quadros: percentual perdido em cada carga
• Back-to-back: maior rajada suportada sem perda

Na medição de perda, o teste parte da carga máxima e a reduz em etapas, até obter duas medições consecutivas sem perda.


#PARÂMETROS QUE DEFINEM O RESULTADO

• Banda máxima: deve corresponder à taxa contratada, observando se ela é expressa em L1, L2 ou L3
• Tamanho do quadro: quadros menores exigem mais pacotes por segundo
• Tolerância de perda: a RFC define vazão com perda zero
• Duração: a RFC recomenda ao menos 60 segundos para a medição final de vazão
• J-QuickCheck: a verificação prévia pode ajustar a banda máxima, que deve ser conferida antes do início


#LIMITAÇÕES DO LOOPBACK

O resultado reflete a soma dos dois sentidos. Não é possível identificar em qual deles ocorreu a perda, e em circuitos assimétricos a vazão é limitada pelo sentido de menor capacidade.
O refletor também faz parte da medição. Se ele descartar pacotes, a perda será atribuída ao circuito. Por isso, deve ser validado em conexão direta com o testador.
O teste ocupa a banda do circuito e deve ser feito sem tráfego de produção. A RFC 6815 desaconselha seu uso em redes em operação. Para ativar serviços com múltiplas classes de tráfego, a ITU-T Y.1564 é mais indicada.

# Refletor L3 em Windows para testes RFC 2544: avaliação de um adaptador USB Gigabit

Refletor L3 em Python para uso como ponta remota em testes RFC 2544 com o Viavi T-BERD/MTS-5800, e avaliação do seu desempenho a 100 Mbps com um adaptador USB Gigabit de uso comum.

## Resumo

- Com a versão final do script, o conjunto refletiu 100 Mbps sem perda em uma medição de 5 segundos, mas apresentou perdas esporádicas em outras cargas.
- Nessas perdas, a quantidade de quadros registrada pelo Viavi foi igual à de pacotes descartados na interface de rede do Windows, antes da captura pelo script.
- O conjunto é adequado para verificação de conectividade e estimativa de banda. Não é adequado para medição de perda nem para certificação.

## Ambiente de teste

| Item | Descrição |
|---|---|
| Testador | Viavi T-BERD/MTS-5800, software 25.4.1 |
| Adaptador de rede | Realtek USB GbE Family Controller |
| Versão do driver | 10.19.705.2017 |
| Enlace | 1 Gbps, full duplex |
| Topologia | Adaptador conectado diretamente ao testador |
| Software | Windows, Python 3, Scapy e Npcap |

Características do driver relevantes para o teste:

- **Economia de energia:** Selective Suspend, EEE, Advanced EEE, Ethernet Verde e Idle Power Saving estavam ativados.
- **Flow Control:** ativado para recepção e transmissão.
- **Buffer de recepção:** o driver não expõe parâmetro para ajuste.

## Funcionamento

O refletor recebe os pacotes IPv4 destinados ao IP de teste, inverte os endereços MAC e IP de origem e destino e os retransmite pela mesma interface. Também responde a ARP e ICMP Echo para esse IP, que não deve ser configurado no Windows.

```mermaid
sequenceDiagram
    participant V as Viavi (172.31.255.5)
    participant P as Refletor (172.31.255.6)
    V->>P: Pacote de teste
    Note over P: Inversão de MAC e IP
    P->>V: Pacote refletido
```

A inversão não altera os checksums IP, TCP e UDP, o que dispensa o recálculo.

A 100 Mbps (L1), o refletor precisa processar 8.127 pacotes por segundo com pacotes IP de 1500 bytes, ou 11.770 com pacotes de 1024 bytes.

## Versões do script

| Versão | Arquivo | Alterações |
|---|---|---|
| v1 | `refletor_l3.py` | Implementação inicial com Scapy |
| v2 | `refletor_l3_v2.py` | Desativação do Flow Control durante o teste, com restauração ao encerrar |
| v3 | `refletor_l3_v3.py` | Acesso direto ao Npcap, buffer de captura de 16 MB, prioridade alta e contadores de descarte e de falha de envio |

O Flow Control foi desativado porque os pause frames enviados pelo adaptador reduzem a transmissão do testador e podem ocultar perdas.

A v3 elimina a cópia byte a byte feita pelo Scapy na captura. Em rede virtual Linux, com pacotes de 1500 bytes:

| Taxa (pacotes/s) | Perda na v2 | Perda na v3 |
|---|---|---|
| 8.127 | 0% | 0% |
| 30.000 | 33,8% | 0% |
| 80.000 | não testado | 0% |

Esses valores comparam apenas o código e não representam o desempenho em Windows com interface física.

## Resultados

Todas as medições tiveram duração de 5 segundos.

### Condições e vazão

| Teste | Script | Pacote (bytes) | Tolerância de perda | Vazão L1 (Mbps) | Latência RTD (ms) | Pause frames | Relatório |
|---|---|---|---|---|---|---|---|
| 1 | v1 | 1024 | 15% | 31,68 | 1,04 | Sim | [PDF](teste-1-rfc2544.pdf) |
| 2 | v1 | 1024 | 15% | 72,18 | 119,18 | Sim | [PDF](teste-2-rfc2544.pdf) |
| 3 | v1 | 1024 | 15% | 82,91 | 116,83 | Sim | [PDF](teste-3-rfc2544.pdf) |
| 4 | v2 | 1500 | 15% | 90,13 | 0,65 | Não | [PDF](teste-4-rfc2544.pdf) |
| 5 | v3 | 1500 | 0% | 52,91 | 0,30 | Não | [PDF](teste-5-rfc2544.pdf) |
| 6 | v3 | 1500 | 0% | 87,62 | 0,28 | Não | [PDF](teste-6-rfc2544.pdf) |

Observações:

- No teste 1, a banda máxima foi limitada a 31,68 Mbps pelo J-QuickCheck.
- A tolerância de perda na medição de vazão passou de 15% para 0% no teste 5. As vazões dos testes 1 a 4 não são comparáveis às dos testes 5 e 6.
- No teste 6, a economia de energia do adaptador foi desativada.
- A latência foi medida na vazão obtida em cada teste.

### Perda de quadros por carga

| Carga L1 (Mbps) | Teste 2 | Teste 3 | Teste 4 | Teste 5 | Teste 6 |
|---|---|---|---|---|---|
| 50 | 13,81% | 0% | 0% | – | – |
| 60 | 0% | 0% | 0,02% | – | 0% |
| 70 | 10,87% | 2,32% | 0,13% | 0% | 0% |
| 80 | 37,64% | 11,34% | 0,12% | 0% | 0,42% |
| 90 | 13,20% | 19,07% | 9,21% | 0,85% | 0,28% |
| 100 | – | – | – | 0,27% | 0% |

Os testes 2 e 3 usaram o mesmo script e indicam variação relevante entre execuções. Entre os testes 3 e 4 mudaram o script e o tamanho do pacote, portanto a melhora não pode ser atribuída a um único fator.

## Localização da perda

Ao final da execução que incluiu o teste 5, a v3 registrou 772.252 pacotes refletidos, sem descartes na captura e sem falhas de envio. A perda informada pelo Viavi, portanto, ocorria fora do script.

No teste 6, o contador de descartes de recepção da interface foi lido a cada segundo:

```powershell
(Get-NetAdapterStatistics -Name "Ethernet").ReceivedDiscardedPackets
```

| Carga L1 (Mbps) | Quadros perdidos (Viavi) | Pacotes descartados (interface) |
|---|---|---|
| 80 | 139 | 139 |
| 90 | 103 | 103 |

A correspondência indica que os pacotes foram descartados na recepção, antes de chegarem ao Npcap.

A perda não acompanhou o aumento da carga: houve descarte a 80 e 90 Mbps, mas não a 100 Mbps. Considerando a taxa de pacotes, os descartes equivalem a interrupções de aproximadamente 14 ms (90 Mbps) e 21 ms (80 Mbps). O comportamento é compatível com pausas momentâneas no esvaziamento da fila de recepção, e não com limite de vazão.

## Limitações da análise

- **Causa não isolada.** Os dados localizam o descarte na recepção da interface, mas não distinguem entre adaptador, driver, barramento USB e atraso do sistema operacional.
- **Segunda interface.** Uma coleta preliminar em outra interface do mesmo computador também registrou descartes. Ainda não há relatório do Viavi correlacionado a ela.
- **Economia de energia.** A vazão sem perda aumentou de 52,91 para 87,62 Mbps após a desativação, mas houve apenas uma execução em cada condição.
- **Duração.** Medições de 5 segundos podem não capturar eventos esporádicos.

## Aplicação recomendada

| Uso | Adequado |
|---|---|
| Verificação de conectividade L3 | Sim |
| Estimativa de banda e latência | Sim, com ressalvas |
| Medição de perda de quadros | Não |
| Certificação de circuito | Não |

Antes de usar o refletor em um circuito, recomenda-se validá-lo conectado diretamente ao testador e monitorar o contador de descartes durante a medição. Para certificação, deve-se usar um segundo testador ou um refletor dedicado.

## Uso

Requisitos: Windows, Python 3, [Npcap](https://npcap.com) e Scapy.

```powershell
py -m pip install scapy
```

Execução em PowerShell com privilégios de administrador:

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

O enlace é interrompido por alguns segundos quando o Flow Control é alterado. O teste deve ser iniciado somente após a mensagem "ativo". O script deve ser encerrado com Ctrl+C; se for interrompido de outra forma, a configuração pode ser recuperada com:

```powershell
py refletor_l3_v3.py --iface "Ethernet" --restaurar
```

Restrições: somente IPv4, sem tag VLAN e sem suporte ao comando automático de *loop up* do Viavi.

## Trabalhos futuros

- Correlacionar os descartes da segunda interface com o relatório do Viavi.
- Repetir os testes com uma versão atual do driver.
- Executar medições de 30 segundos, com repetição em cada condição.



---

Os dados de identificação foram removidos dos relatórios, sem alteração dos resultados. Projeto independente, sem vínculo com a VIAVI Solutions ou a Realtek.
