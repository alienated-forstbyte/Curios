FROM alpine:3.21

LABEL waybar.module="utility"
LABEL waybar.description="Clock, memory, battery, clipboard & terminal launcher"

RUN apk add --no-cache \
    bash \
    jq \
    python3 \
    tzdata

COPY items.json services.json /app/
COPY scripts/ /app/scripts/
RUN chmod +x /app/scripts/waybar-plugin
WORKDIR /app

CMD ["python3", "/app/scripts/waybar-daemon.py"]
