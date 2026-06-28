FROM alpine:3.21

LABEL waybar.module="network"
LABEL waybar.description="Wi-Fi, Bluetooth & Tailscale status module"

RUN echo "https://dl-cdn.alpinelinux.org/alpine/v3.21/community" >> /etc/apk/repositories && \
    apk add --no-cache \
    bash \
    bluez \
    jq \
    networkmanager \
    networkmanager-cli \
    python3 \
    tailscale \
    tzdata

COPY items.json services.json /app/
COPY scripts/ /app/scripts/
RUN chmod +x /app/scripts/waybar-plugin
WORKDIR /app

CMD ["python3", "/app/scripts/waybar-daemon.py"]
