# Headless 26.3 Fabric client for the AIBrain connector (Xvfb + Mesa llvmpipe).
# linux/amd64 on purpose: Mojang ships LWJGL natives for linux x86_64 only, not
# linux-arm64. On Apple Silicon Docker Desktop runs it under Rosetta.
FROM --platform=linux/amd64 eclipse-temurin:25-jdk

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
        xvfb xauth python3 ca-certificates curl \
        libgl1 libglx-mesa0 libgl1-mesa-dri libegl1 libgles2 \
        libx11-6 libxext6 libxrandr2 libxcursor1 libxi6 libxinerama1 libxxf86vm1 libxrender1 libxtst6 \
        libasound2t64 libpulse0 libfreetype6 \
    && rm -rf /var/lib/apt/lists/*

ENV DISPLAY=:99 \
    LIBGL_ALWAYS_SOFTWARE=1 \
    GALLIUM_DRIVER=llvmpipe \
    CONNECTOR_ROOT=/connector

COPY entrypoint.sh /usr/local/bin/connector-entrypoint
RUN chmod +x /usr/local/bin/connector-entrypoint
WORKDIR /app
ENTRYPOINT ["connector-entrypoint"]
