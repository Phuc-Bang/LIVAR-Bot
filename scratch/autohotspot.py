#!/usr/bin/env python3
import os
import sys
import time
import subprocess

# Configs
AP_SSID = "LIVAR-Bot-Setup"
AP_PASS = "12345678"
AP_IP = "192.168.4.1"

NETPLAN_PATH = "/etc/netplan/50-cloud-init.yaml"
NETPLAN_BAK_PATH = "/etc/netplan/50-cloud-init.yaml.bak"

def run_cmd(cmd):
    try:
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        return res.returncode == 0, res.stdout, res.stderr
    except Exception as e:
        return False, "", str(e)

def has_wifi_connection():
    # Check if wlan0 has an IP address (excluding 192.168.4.1)
    ok, out, _ = run_cmd("ip -4 addr show wlan0")
    if ok and "inet " in out:
        for line in out.splitlines():
            if "inet " in line and AP_IP not in line:
                return True
    return False

def start_ap_mode():
    print("Switching to AP mode...")
    
    # 1. Back up netplan configuration if present and contains wifi config
    has_wifi_config = False
    if os.path.exists(NETPLAN_PATH):
        with open(NETPLAN_PATH, "r") as f:
            content = f.read()
            if "wifis" in content and "wlan0" in content:
                has_wifi_config = True
                
    if has_wifi_config and not os.path.exists(NETPLAN_BAK_PATH):
        os.rename(NETPLAN_PATH, NETPLAN_BAK_PATH)
        
    # 2. Write empty/clean netplan configuration that ignores wlan0
    # This prevents systemd-networkd from running DHCP/wpa_supplicant on wlan0
    clean_yaml = """network:
  version: 2
  ethernets:
    eth0:
      optional: true
      dhcp4: true
"""
    with open(NETPLAN_PATH, "w") as f:
        f.write(clean_yaml)
        
    run_cmd("sudo netplan apply")
    time.sleep(2)
    
    # 3. Bring down and up wlan0, flush IP, set static IP
    run_cmd("sudo ip link set dev wlan0 down")
    run_cmd("sudo ip addr flush dev wlan0")
    run_cmd("sudo ip link set dev wlan0 up")
    run_cmd("sudo ip addr add 192.168.4.1/24 dev wlan0")
    
    # 4. Generate hostapd.conf
    hostapd_conf = f"""interface=wlan0
driver=nl80211
ssid={AP_SSID}
hw_mode=g
channel=7
wmm_enabled=0
macaddr_acl=0
auth_algs=1
ignore_broadcast_ssid=0
wpa=2
wpa_passphrase={AP_PASS}
wpa_key_mgmt=WPA-PSK
wpa_pairwise=TKIP
rsn_pairwise=CCMP
"""
    with open("/etc/hostapd/hostapd.conf", "w") as f:
        f.write(hostapd_conf)
        
    # 5. Generate dnsmasq.conf
    dnsmasq_conf = """interface=wlan0
dhcp-range=192.168.4.2,192.168.4.20,255.255.255.0,24h
"""
    with open("/etc/dnsmasq.conf", "w") as f:
        f.write(dnsmasq_conf)
        
    # 6. Stop wpa_supplicant on wlan0 if running
    run_cmd("sudo wpa_cli -i wlan0 terminate || true")
    
    # 7. Start dnsmasq and hostapd
    run_cmd("sudo systemctl restart dnsmasq")
    run_cmd("sudo systemctl restart hostapd")
    print("AP mode started successfully.")

def start_sta_mode():
    print("STA config present, checking connection...")
    # Wait up to 30 seconds for Wi-Fi association and IP
    for _ in range(30):
        if has_wifi_connection():
            print("Successfully connected to Wi-Fi. Staying in STA mode.")
            return True
        time.sleep(1)
        
    print("Failed to connect to Wi-Fi after 30 seconds.")
    return False

def main():
    # If backup netplan exists, restore it on startup to try connecting first
    if os.path.exists(NETPLAN_BAK_PATH):
        print("Restoring STA netplan config for startup connection attempt...")
        if os.path.exists(NETPLAN_PATH):
            os.remove(NETPLAN_PATH)
        os.rename(NETPLAN_BAK_PATH, NETPLAN_PATH)
        run_cmd("sudo netplan apply")
        time.sleep(5)
        
    # Stop hostapd and dnsmasq initially
    run_cmd("sudo systemctl stop hostapd dnsmasq || true")
    
    # Check if a Wi-Fi config is present in Netplan
    has_wifi_config = False
    if os.path.exists(NETPLAN_PATH):
        with open(NETPLAN_PATH, "r") as f:
            content = f.read()
            if "wifis" in content and "wlan0" in content:
                has_wifi_config = True
                
    if has_wifi_config:
        success = start_sta_mode()
        if success:
            return
            
    # Fallback to AP mode
    start_ap_mode()

if __name__ == "__main__":
    main()
