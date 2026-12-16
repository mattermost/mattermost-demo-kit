# The demo kit's recorder: a virtual display, Chromium, ffmpeg, Kokoro TTS (CPU), Node and the Docker CLI.
# Built and run by bin/demo; the kit is mounted at the same path as on the host, and the host's
# Docker socket is mounted so the demo stack runs as sibling containers.
FROM mcr.microsoft.com/playwright:v1.62.1-noble

RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      ffmpeg xvfb fontconfig fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji espeak-ng \
      python3-venv python3-pip ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=docker:28-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker/compose-bin:v2.40.3 /docker-compose /usr/local/lib/docker/cli-plugins/docker-compose

RUN python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -q torch==2.11.* torchaudio==2.11.* --index-url https://download.pytorch.org/whl/cpu
# demo-requirements.txt is every demo's requirements.txt, concatenated by bin/demo.
COPY engine/requirements.txt .cache/build/demo-requirements.txt /tmp/kit/
RUN /opt/venv/bin/pip install --no-cache-dir -q -r /tmp/kit/requirements.txt -r /tmp/kit/demo-requirements.txt \
    && rm -rf /tmp/kit

# Node resolves packages by walking up to /node_modules, so the director finds them from the mounted kit.
COPY engine/director/package.json engine/director/package-lock.json /
RUN cd / && npm ci --silent && rm -f /package.json /package-lock.json

ENV PATH=/opt/venv/bin:/node_modules/.bin:$PATH \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PYTHONDONTWRITEBYTECODE=1 \
    DEMO_RUNNER=container
