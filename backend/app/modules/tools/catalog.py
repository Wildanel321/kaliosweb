from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class KaliToolSpec:
    package: str
    binary: str
    name: str
    category: str
    summary: str
    metapackage: bool = False


KALI_TOOLS_CATALOG: tuple[KaliToolSpec, ...] = (
    KaliToolSpec("nmap", "nmap", "Nmap", "Information Gathering", "Network discovery and port scanner"),
    KaliToolSpec("masscan", "masscan", "Masscan", "Information Gathering", "High-speed asynchronous TCP port scanner"),
    KaliToolSpec("dnsrecon", "dnsrecon", "DNSRecon", "Information Gathering", "DNS enumeration and zone transfer scanner"),
    KaliToolSpec("nikto", "nikto", "Nikto", "Web Applications", "Web server misconfiguration and vulnerability scanner"),
    KaliToolSpec("gobuster", "gobuster", "Gobuster", "Web Applications", "Directory, DNS, and virtual host brute-forcer"),
    KaliToolSpec("ffuf", "ffuf", "ffuf", "Web Applications", "Fast web fuzzer for directories, parameters, and headers"),
    KaliToolSpec("sqlmap", "sqlmap", "sqlmap", "Web Applications", "Automated SQL injection detection and exploitation"),
    KaliToolSpec("wpscan", "wpscan", "WPScan", "Web Applications", "WordPress security scanner"),
    KaliToolSpec("hydra", "hydra", "THC-Hydra", "Password Attacks", "Parallelized network login cracker"),
    KaliToolSpec("john", "john", "John the Ripper", "Password Attacks", "Offline password hash cracker"),
    KaliToolSpec("hashcat", "hashcat", "Hashcat", "Password Attacks", "GPU and CPU accelerated password recovery"),
    KaliToolSpec("tcpdump", "tcpdump", "tcpdump", "Wireless & Sniffing", "Command-line packet analyzer"),
    KaliToolSpec("tshark", "tshark", "TShark", "Wireless & Sniffing", "Terminal network protocol analyzer"),
    KaliToolSpec("aircrack-ng", "aircrack-ng", "Aircrack-ng", "Wireless & Sniffing", "802.11 wireless auditing suite"),
    KaliToolSpec("metasploit-framework", "msfconsole", "Metasploit Framework", "Exploitation & Post", "Modular penetration testing framework"),
    KaliToolSpec("netcat-traditional", "nc", "Netcat", "Exploitation & Post", "TCP/UDP networking utility"),
    KaliToolSpec("binwalk", "binwalk", "Binwalk", "Forensics & Reverse", "Firmware extraction and binary analysis"),
    KaliToolSpec("radare2", "radare2", "radare2", "Forensics & Reverse", "Reverse engineering framework and disassembler"),
    KaliToolSpec("kali-tools-top10", "nmap", "Kali Top 10", "Metapackages", "Curated bundle of top 10 Kali tools", metapackage=True),
    KaliToolSpec("kali-tools-web", "nikto", "Kali Web Suite", "Metapackages", "Metapackage for web application assessment", metapackage=True),
    KaliToolSpec("kali-tools-information-gathering", "nmap", "Kali Recon Suite", "Metapackages", "Metapackage for OSINT and active recon", metapackage=True),
)

CATALOG_BY_PACKAGE = {item.package: item for item in KALI_TOOLS_CATALOG}
