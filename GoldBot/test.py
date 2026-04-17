from scapy.all import sniff, DNSQR, IP

def process_packet(packet):
    # First, make sure the packet has an IP layer and a DNS Query layer
    if packet.haslayer(IP) and packet.haslayer(DNSQR):
        source_ip = packet[IP].src
        # Extract the website name (qname)
        website = packet[DNSQR].qname.decode('utf-8')
        
        print(f"[!] Device {source_ip} is looking for: {website}")

print("Starting Sniffer on Windows... Press Ctrl+C to stop.")

# We remove the filter="udp port 53" for a moment to see if it's more stable
# store=0 keeps memory usage low
sniff(prn=process_packet, store=0)