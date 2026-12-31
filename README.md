# Streamfeed

Streamfeed takes one live RTMP camera feed and serves a fresh JPEG on request. A GoPro HERO10 can send the feed over home Wi-Fi while a computer running Board Capture reads snapshots over HTTPS.

```text
HERO10  ->  NAS TCP 1935  ->  MediaMTX
                                 ^
                           FFmpeg reads one keyframe per request
                                 |
Board Capture  ->  Traefik HTTPS 443  ->  Streamfeed HTTP 8080
```

MediaMTX keeps the incoming stream in memory with recording disabled. FFmpeg runs only when a snapshot is requested, discards audio, and pipes one JPEG to the client. There is no media directory, saved video, or last-picture fallback. The camera sends video and potentially audio for the entire live session. Board Capture can still save observations on its own computer.

## Deploy with Portainer

Use Docker Standalone. This stack shares the existing Traefik network and needs no database, message broker, host volume, Docker socket or extra Traefik entrypoint. The DNS name must resolve on both the GoPro network and the viewer network to the NAS running Traefik.

1. Run `python configure.py camera.example.net 192.168.1.10 192.168.1.0/24` on a trusted computer, substituting your hostname, NAS IPv4 address and permitted client network. It creates **private/portainer.env** and **private/connections.txt**. Keep both private. The generated keys grant separate publishing and snapshot access.
2. Portainer can pull the public `ghcr.io/doirun/streamfeed:main` image anonymously. Leave registry authentication off. The camera and snapshot keys in the stack remain private.
3. Choose **Stacks → Add stack → Repository**. Name the stack `streamfeed`. Use `https://github.com/DoIRun/streamfeed.git` with Git authentication off, reference `refs/heads/main` and Compose path `portainer-stack.yml`. Alternatively, upload that YAML in the [Portainer stack editor](https://docs.portainer.io/user/docker/stacks/add).
4. Load **portainer.env** in the stack's environment variables and deploy. Only the NAS LAN address receives TCP 1935. Keep that port off the internet. Plain RTMP carries the camera key and stream unencrypted. Use it on a trusted LAN. HTTPS uses the external `traefik_proxy` network, `websecure` entrypoint and `cloudflare` resolver. The snapshot service has no HTTP host port.
5. Open the health URL from **connections.txt**. Expect `Receiver running` even while the camera is off. If Traefik returns 403, check the client address it sees against `STREAMFEED_LAN`. If TLS fails, check the DNS record and the existing certificate resolver.

The deployment uses the tested `main` image. To pin or roll back a build, set `STREAMFEED_TAG` to `sha-<full Git commit>` and redeploy. Set `RTMP_PORT` if TCP 1935 is busy and use the same port in Quik. Stop the stack between games if desired.

## Start a game

1. Pair the GoPro with Quik. On the camera screen, open **Live Stream → RTMP**. Some Quik versions show **Control Your GoPro → Live → Set Up Live → RTMP**. Select home Wi-Fi.
2. Paste the complete RTMP URL from **connections.txt** into Quik. Select 1080p, turn off saving a copy to the SD card, and start the stream. See [GoPro's RTMP instructions](https://gopro.my.site.com/GoProSupportHUB/s/article/How-To-Live-Stream-From-Your-GoPro?language=en_US).
3. Open the live JPEG URL from that file. Refresh to request another frame. Use the same URL for Board Capture. With calibration markers on the table, run the first command once. Recalibrate after moving the camera or changing stream dimensions.

```sh
board-capture calibrate --snapshot-url "https://HOST/READ_KEY/snapshot.jpg" --output table.json
board-capture snapshot --snapshot-url "https://HOST/READ_KEY/snapshot.jpg" --layout table.json --output observations
board-capture watch --snapshot-url "https://HOST/READ_KEY/snapshot.jpg" --layout table.json --interval 4 --output observations
```

4. Stop the live stream in Quik when done. An offline request returns HTTP 503. Restart the Board Capture watcher if it exits during an interruption.

## How snapshots behave

| Request or result | Meaning |
| --- | --- |
| `rtmp://HOST:1935/live/PUBLISH_KEY` | One publisher at a time. Only the internal FFmpeg process can read RTMP. |
| `GET /healthz` | The receiver is up. This does not require a live camera. |
| `GET /SNAPSHOT_KEY/snapshot.jpg` | One uncached JPEG at the stream's resolution. A 1080p feed produces 1920 × 1080 pixels. |
| 404 | Wrong key or path. |
| 503 | Camera offline, no usable keyframe within six seconds, or both decoder slots busy. |

Each request waits for the next video keyframe. A stream with a two-second keyframe interval can add roughly two seconds per observation. The original photo-mode resolution is unavailable. If Quik cannot connect, check Wi-Fi isolation, DNS on the camera network and the NAS firewall. The publish key and snapshot key must be distinct, each 16–64 letters, digits, hyphens or underscores. These URLs are credentials. The stack disables access logs for this Traefik router, but browsers and command history can retain URLs. Rotate the keys by generating a fresh private directory and reloading the stack variables.

## Build and verification

Run `python tests/smoke.py` with Docker Compose v2 and Python 3.11 or newer. The test builds the image, starts a temporary loopback stack, and publishes synthetic H.264 with silent AAC. It checks two distinct JPEGs, rejected keys, and HTTP 503 before and after the stream. No real camera or NAS is used.

The default `compose.yaml` is a local development stack bound to loopback with HTTP on port 8787. Set `PUBLISH_KEY` and `SNAPSHOT_KEY` before running `docker compose up --build`. Use the separate `portainer-stack.yml` for the NAS. Pushes to main must pass the test before GitHub Actions publishes Linux AMD64 and ARM64 images to GHCR. No NAS settings or camera credentials belong in the build.

## License

Streamfeed's own code is available under the [MIT License](LICENSE). The image also includes [MediaMTX](third_party/mediamtx/LICENSE), [FFmpeg](https://ffmpeg.org/legal.html), Python, Waitress and other Alpine packages. Each dependency retains its own license.
