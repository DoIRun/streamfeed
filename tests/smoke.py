"""Exercise the real Docker receiver with disposable keys and a synthetic H.264 stream."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener


ROOT = Path(__file__).resolve().parents[1]
PROJECT = "streamfeed-check-" + secrets.token_hex(4)
PUBLISH = secrets.token_hex(16)
READ = secrets.token_hex(16)
ENV = dict(os.environ, NAS_IP="127.0.0.1", SNAPSHOT_PORT="0", RTMP_PORT="0",
           PUBLISH_KEY=PUBLISH, SNAPSHOT_KEY=READ, STREAMFEED_DOMAIN="camera.example.test",
           STREAMFEED_LAN="192.0.2.0/24", STREAMFEED_TAG="main")
CLIENT = build_opener(ProxyHandler({}))


def compose(*args, file="compose.yaml"):
    return subprocess.check_output(
        ["docker", "compose", "-p", PROJECT, "-f", file, *args], cwd=ROOT, env=ENV,
        text=True, timeout=300,
    ).strip()


def request(url, status):
    try:
        response = CLIENT.open(url, timeout=8)
    except HTTPError as error:
        response = error
    with response:
        assert response.status == status, (response.status, status)
        assert response.headers["Cache-Control"] == "no-store"
        if status == 200 and url.endswith(".jpg"):
            assert response.headers.get_content_type() == "image/jpeg"
        return response.read()


def check_stack():
    config = compose("config", "--format", "json", file="portainer-stack.yml")
    service = json.loads(config)["services"]["streamfeed"]
    assert [p["target"] for p in service["ports"]] == [1935]
    assert service["read_only"] and "traefik_proxy" in service["networks"]
    labels = service["labels"]
    assert labels["traefik.http.services.streamfeed.loadbalancer.server.port"] == "8080"
    assert labels["traefik.http.routers.streamfeed.rule"] == "Host(`camera.example.test`)"
    assert PUBLISH not in str(labels) and READ not in str(labels)


def test():
    check_stack()
    try:
        compose("up", "--build", "-d", "--wait", "--wait-timeout", "45")
        base = "http://" + compose("port", "relay", "8080")
        still = f"{base}/{READ}/snapshot.jpg"
        request(base + "/healthz", 200)
        request(f"{base}/{PUBLISH}/snapshot.jpg", 404)
        request(still, 503)
        # A different container on the Compose bridge acts as the camera.
        camera = compose(
            "run", "--rm", "--no-deps", "-d", "--entrypoint", "ffmpeg", "relay",
            "-nostdin", "-v", "error", "-re", "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30",
            "-f", "lavfi", "-i", "anullsrc", "-t", "30", "-c:v", "libx264",
            "-threads", "2", "-preset", "ultrafast", "-tune", "zerolatency", "-g", "60",
            "-c:a", "aac", "-f", "flv", f"rtmp://relay:1935/live/{PUBLISH}",
        )
        try:
            time.sleep(2)
            frames = [request(still, 200) for _ in range(2)]
            assert frames[0] != frames[1]
            assert all(x.startswith(b"\xff\xd8\xff") and x.endswith(b"\xff\xd9") for x in frames)
            request(base + "/wrong/snapshot.jpg", 404)
        finally:
            subprocess.run(["docker", "stop", "-t", "2", camera], check=True, timeout=15)
        request(still, 503)
        request(base + "/healthz", 200)
        print("Portainer config, offline, live, key isolation and disconnect checks passed.")
    except Exception:
        print(compose("logs", "--tail", "30", "relay"))
        raise
    finally:
        compose("down", "--remove-orphans")


if __name__ == "__main__":
    test()
