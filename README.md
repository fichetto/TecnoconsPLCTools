# Tecnocons Tools

Collezione di strumenti per il monitoraggio e testing dell'hardware Raspberry Pi 5.

## Hardware Configuration

- **Raspberry Pi 5**
- **UPS X1200** - Alimentazione ininterrotta con batteria
- **Innomaker CAN Adapter** - Dual port CAN interface (can0, can1)

## Tools

### 1. Hardware Monitor (`tools/hardware_monitor.py`)

Test continuativo dell'hardware con monitoraggio in tempo reale di:

#### UPS X1200
- Tensione batteria (V)
- Corrente (mA)
- Percentuale carica batteria
- Stato alimentazione AC

#### CAN Interfaces (can0, can1)
- Stato interfaccia (UP/DOWN)
- CAN state (ERROR-ACTIVE/ERROR-PASSIVE/BUS-OFF)
- Bitrate
- Statistiche pacchetti RX/TX
- Contatori errori

#### System
- Temperatura CPU
- Utilizzo memoria RAM
- Uptime sistema

#### Utilizzo

```bash
# Rendi eseguibile
chmod +x /home/pi/tecnocons/tools/hardware_monitor.py

# Esegui monitor
python3 /home/pi/tecnocons/tools/hardware_monitor.py

# Oppure direttamente
./tools/hardware_monitor.py
```

#### Log

I dati vengono salvati in formato JSON in:
```
/home/pi/tecnocons/logs/hardware_monitor.log
```

Ogni riga contiene un snapshot completo dei dati hardware con timestamp.

## Future Tools

Altri tools verranno aggiunti in questa directory secondo necessità.

## Directory Structure

```
tecnocons/
├── README.md
├── tools/
│   └── hardware_monitor.py
└── logs/
    └── hardware_monitor.log
```
