"""Create private, local Portainer settings and matching connection instructions."""
import argparse
import ipaddress
import re
import secrets
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", help="Pi-hole hostname without scheme or port")
    parser.add_argument("address", type=ipaddress.IPv4Address, help="NAS LAN IPv4 address")
    parser.add_argument("lan", type=ipaddress.IPv4Network, help="Allowed client network in CIDR notation")
    parser.add_argument("--port", type=int, default=1935, help="RTMP host port")
    parser.add_argument("--output", type=Path, default=Path("private"))
    args = parser.parse_args()
    host = args.domain.lower()
    if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", host) or not 1 <= args.port <= 65535:
        parser.error("Enter a valid DNS name and TCP port.")
    if args.address.is_unspecified or args.lan.prefixlen == 0:
        parser.error("Select one LAN address and a restricted client network.")
    publish, read = secrets.token_hex(16), secrets.token_hex(16)
    path = args.output
    if path.exists():
        parser.error("Choose a new output directory to avoid replacing existing keys.")
    path.mkdir(mode=0o700, parents=True)
    (path / "portainer.env").write_text(
        f"STREAMFEED_DOMAIN={host}\nNAS_IP={args.address}\nSTREAMFEED_LAN={args.lan}\n"
        f"RTMP_PORT={args.port}\nPUBLISH_KEY={publish}\nSNAPSHOT_KEY={read}\n", encoding="ascii"
    )
    image = f"https://{host}/{read}/snapshot.jpg"
    (path / "connections.txt").write_text(
        f"Keep both URLs private.\n\nGoPro Quik RTMP destination\nrtmp://{host}:{args.port}/live/{publish}\n\n"
        f"Receiver health\nhttps://{host}/healthz\n\nLive JPEG\n{image}\n\n"
        f'Board Capture test on the PC\nboard-capture snapshot --snapshot-url "{image}" --output observations\n\n'
        f'Watch the table\nboard-capture watch --snapshot-url "{image}" --interval 4 --output observations\n',
        encoding="ascii",
    )
    print(f"Created portainer.env and connections.txt in {path.resolve()}. Keep these files private.")


if __name__ == "__main__":
    main()
