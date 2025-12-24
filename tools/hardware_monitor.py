#!/usr/bin/env python3
"""
Tecnocons Hardware Monitoring Tool
Raspberry Pi 5 + UPS X1200 + Innomaker CAN (dual port)

Test continuativo dell'hardware:
- UPS X1200: tensione, corrente, percentuale batteria, stato AC
- CAN0 e CAN1: stato interfacce, errori, statistiche
- Sistema: temperatura CPU, memoria, uptime
"""

import time
import subprocess
import json
from datetime import datetime
from pathlib import Path

# Configurazione
CHECK_INTERVAL = 10  # secondi tra ogni check
LOG_FILE = "/home/pi/tecnocons/logs/hardware_monitor.log"
I2C_BUS = 1
UPS_ADDR = 0x36

class Colors:
    """Codici colore ANSI per output terminale"""
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def run_command(cmd):
    """Esegue comando shell e ritorna output"""
    try:
        result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=5)
        return result.stdout.strip()
    except Exception as e:
        return f"ERROR: {e}"

def read_i2c_word(bus, addr, register):
    """Legge word (16-bit) da I2C"""
    try:
        cmd = f"sudo i2cget -y {bus} 0x{addr:02x} 0x{register:02x} w"
        result = run_command(cmd)
        if result.startswith("0x"):
            # Swap bytes (little endian)
            value = int(result, 16)
            return ((value & 0xFF) << 8) | ((value & 0xFF00) >> 8)
        return None
    except:
        return None

def get_ups_data():
    """Legge dati UPS X1200 via I2C"""
    data = {}

    # Voltage (register 0x02)
    voltage_raw = read_i2c_word(I2C_BUS, UPS_ADDR, 0x02)
    if voltage_raw:
        data['voltage'] = voltage_raw * 78.125 / 1000000  # MAX17048 formula: LSB = 78.125µV

    # Current (register 0x04)
    current_raw = read_i2c_word(I2C_BUS, UPS_ADDR, 0x04)
    if current_raw:
        # Signed 16-bit
        if current_raw > 32767:
            current_raw = current_raw - 65536
        data['current'] = current_raw * 0.1525878  # mA

    # Battery percentage (register 0x06)
    battery_raw = read_i2c_word(I2C_BUS, UPS_ADDR, 0x06)
    if battery_raw:
        data['battery_percent'] = min(100, max(0, battery_raw))

    # AC Power status via GPIO 6
    gpio_status = run_command("cat /sys/class/gpio/gpio6/value 2>/dev/null || echo '1'")
    data['ac_present'] = gpio_status == "1"

    return data

def get_can_stats(interface):
    """Ottiene statistiche interfaccia CAN"""
    stats = {}

    # Stato interfaccia
    ip_output = run_command(f"ip -details link show {interface}")
    if "state UP" in ip_output:
        stats['status'] = 'UP'

        # Estrai bitrate
        if "bitrate" in ip_output:
            bitrate = ip_output.split("bitrate ")[1].split()[0]
            stats['bitrate'] = bitrate

        # Estrai CAN state
        if "can state" in ip_output:
            can_state = ip_output.split("can state ")[1].split()[0]
            stats['can_state'] = can_state
    else:
        stats['status'] = 'DOWN'

    # Statistiche errori
    err_output = run_command(f"ip -s link show {interface}")
    if err_output:
        lines = err_output.split('\n')
        for i, line in enumerate(lines):
            if 'RX:' in line and i+1 < len(lines):
                rx_stats = lines[i+1].split()
                if len(rx_stats) >= 3:
                    stats['rx_packets'] = rx_stats[0]
                    stats['rx_errors'] = rx_stats[2]
            if 'TX:' in line and i+1 < len(lines):
                tx_stats = lines[i+1].split()
                if len(tx_stats) >= 3:
                    stats['tx_packets'] = tx_stats[0]
                    stats['tx_errors'] = tx_stats[2]

    return stats

def get_system_info():
    """Ottiene info sistema"""
    info = {}

    # Temperatura CPU
    temp_raw = run_command("cat /sys/class/thermal/thermal_zone0/temp")
    if temp_raw.isdigit():
        info['cpu_temp'] = float(temp_raw) / 1000

    # Memoria
    mem_info = run_command("free -m | grep Mem")
    if mem_info:
        parts = mem_info.split()
        if len(parts) >= 7:
            info['mem_total'] = parts[1]
            info['mem_used'] = parts[2]
            info['mem_available'] = parts[6]

    # Uptime
    uptime = run_command("uptime -p")
    info['uptime'] = uptime.replace("up ", "")

    return info

def format_status(value, threshold_good, threshold_warn, higher_is_better=True, format_spec=".0f"):
    """Formatta valore con colore basato su soglie"""
    formatted_value = format(value, format_spec)
    if higher_is_better:
        if value >= threshold_good:
            return f"{Colors.GREEN}{formatted_value}{Colors.RESET}"
        elif value >= threshold_warn:
            return f"{Colors.YELLOW}{formatted_value}{Colors.RESET}"
        else:
            return f"{Colors.RED}{formatted_value}{Colors.RESET}"
    else:
        if value <= threshold_good:
            return f"{Colors.GREEN}{formatted_value}{Colors.RESET}"
        elif value <= threshold_warn:
            return f"{Colors.YELLOW}{formatted_value}{Colors.RESET}"
        else:
            return f"{Colors.RED}{formatted_value}{Colors.RESET}"

def print_header():
    """Stampa header del report"""
    print(f"\n{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}  TECNOCONS Hardware Monitor - Raspberry Pi 5{Colors.RESET}")
    print(f"{Colors.CYAN}  Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.CYAN}{'='*80}{Colors.RESET}\n")

def print_report(ups_data, can0_stats, can1_stats, system_info):
    """Stampa report hardware"""

    # UPS Status
    print(f"{Colors.BOLD}{Colors.BLUE}📊 UPS X1200 Status:{Colors.RESET}")
    if ups_data.get('voltage'):
        voltage = ups_data['voltage']
        v_color = Colors.GREEN if 4.5 <= voltage <= 5.5 else Colors.RED
        print(f"  Voltage:    {v_color}{voltage:.2f} V{Colors.RESET}")

    if ups_data.get('current'):
        current = ups_data['current']
        print(f"  Current:    {current:.0f} mA")

    if ups_data.get('battery_percent') is not None:
        battery = ups_data['battery_percent']
        b_status = format_status(battery, 50, 20)
        print(f"  Battery:    {b_status} %")

    ac_status = "✓ Present" if ups_data.get('ac_present') else "✗ ABSENT"
    ac_color = Colors.GREEN if ups_data.get('ac_present') else Colors.RED
    print(f"  AC Power:   {ac_color}{ac_status}{Colors.RESET}")

    # CAN Interfaces
    print(f"\n{Colors.BOLD}{Colors.BLUE}🔌 CAN Interfaces:{Colors.RESET}")

    for idx, (iface, stats) in enumerate([('can0', can0_stats), ('can1', can1_stats)]):
        status = stats.get('status', 'UNKNOWN')
        status_color = Colors.GREEN if status == 'UP' else Colors.RED

        print(f"  {iface}:")
        print(f"    Status:     {status_color}{status}{Colors.RESET}")

        if status == 'UP':
            can_state = stats.get('can_state', 'N/A')
            state_color = Colors.GREEN if can_state == 'ERROR-ACTIVE' else Colors.YELLOW
            print(f"    CAN State:  {state_color}{can_state}{Colors.RESET}")
            print(f"    Bitrate:    {stats.get('bitrate', 'N/A')}")
            print(f"    RX packets: {stats.get('rx_packets', '0')} (errors: {stats.get('rx_errors', '0')})")
            print(f"    TX packets: {stats.get('tx_packets', '0')} (errors: {stats.get('tx_errors', '0')})")

    # System Info
    print(f"\n{Colors.BOLD}{Colors.BLUE}💻 System Info:{Colors.RESET}")
    if system_info.get('cpu_temp'):
        temp = system_info['cpu_temp']
        temp_status = format_status(temp, 60, 75, higher_is_better=False)
        print(f"  CPU Temp:   {temp_status} °C")

    if system_info.get('mem_total'):
        mem_used = int(system_info['mem_used'])
        mem_total = int(system_info['mem_total'])
        mem_percent = (mem_used / mem_total) * 100
        mem_status = format_status(mem_percent, 70, 85, higher_is_better=False)
        print(f"  Memory:     {system_info['mem_used']}/{system_info['mem_total']} MB ({mem_status}%)")

    print(f"  Uptime:     {system_info.get('uptime', 'N/A')}")

    print()

def log_data(ups_data, can0_stats, can1_stats, system_info):
    """Salva dati in formato JSON nel log file"""
    log_entry = {
        'timestamp': datetime.now().isoformat(),
        'ups': ups_data,
        'can0': can0_stats,
        'can1': can1_stats,
        'system': system_info
    }

    # Crea directory logs se non esiste
    log_path = Path(LOG_FILE)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Append log entry
    with open(LOG_FILE, 'a') as f:
        f.write(json.dumps(log_entry) + '\n')

def main():
    """Main loop"""
    print(f"{Colors.BOLD}Starting Tecnocons Hardware Monitor...{Colors.RESET}")
    print(f"Log file: {LOG_FILE}")
    print(f"Check interval: {CHECK_INTERVAL} seconds")
    print(f"Press Ctrl+C to stop\n")

    iteration = 0

    try:
        while True:
            iteration += 1

            # Raccolta dati
            ups_data = get_ups_data()
            can0_stats = get_can_stats('can0')
            can1_stats = get_can_stats('can1')
            system_info = get_system_info()

            # Stampa report
            print_header()
            print_report(ups_data, can0_stats, can1_stats, system_info)

            # Log su file
            log_data(ups_data, can0_stats, can1_stats, system_info)

            print(f"{Colors.CYAN}Iteration #{iteration} - Next check in {CHECK_INTERVAL}s{Colors.RESET}")
            print(f"{Colors.CYAN}{'─'*80}{Colors.RESET}")

            time.sleep(CHECK_INTERVAL)

    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Monitor stopped by user{Colors.RESET}")
    except Exception as e:
        print(f"\n\n{Colors.RED}Error: {e}{Colors.RESET}")

if __name__ == "__main__":
    main()
