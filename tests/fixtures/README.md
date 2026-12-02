# Fixtures de Ping

| Arquivo | Origem | Família e localidade |
| --- | --- | --- |
| `iputils-20250605-loopback-v4.txt` | Saída real de iputils 20250605 em Ubuntu 26.04.1 LTS, `ping -4 -c 2 127.0.0.1` | IPv4, C |
| `iputils-20250605-loopback-v6.txt` | Saída real de iputils 20250605 em Ubuntu 26.04.1 LTS, `ping -6 -c 2 ::1` | IPv6, C |

Os demais exemplos estão como texto sintético em `test_ping_metrics.py`. A fixture em português usa os rótulos de iputils 20250605 e um decimal com vírgula para exercitar a variação. BusyBox 1.37.0 e GNU inetutils têm formatos exemplificados a partir dos respectivos fontes. O cenário sintético de BusyBox verifica somente o formato, pois a execução local desse applet foi recusada por permissão. Os destinos limitam-se a loopback e nomes reservados para exemplos.
