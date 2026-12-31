FROM bluenviron/mediamtx:1.23.0 AS media
FROM alpine:3.22

RUN apk add --no-cache ffmpeg python3 py3-waitress
COPY --from=media /mediamtx /usr/local/bin/mediamtx
WORKDIR /app
COPY mediamtx.yml start.sh snapshot.py ./
USER 65534:65534
EXPOSE 1935 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1:8080/healthz || exit 1
ENTRYPOINT ["sh", "/app/start.sh"]
