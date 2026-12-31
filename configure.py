"""Create private, local Portainer settings and matching connection instructions."""
import argparse
import ipaddress
import re
import secrets
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("domain", help="Internal DNS name without scheme or port")
    parser.add_argument("address", type=ipaddress.IPv4Address, help="Docker host LAN IPv4 address")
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
        "Keep the publish and snapshot URLs private.\n\n"
        f"RTMP publish URL\nrtmp://{host}:{args.port}/live/{publish}\n\n"
        f"Receiver health URL\nhttps://{host}/healthz\n\n"
        f"JPEG snapshot URL\n{image}\n",
        encoding="ascii",
    )
    print(f"Created portainer.env and connections.txt in {path.resolve()}. Keep these files private.")


if __name__ == "__main__":
    main()
