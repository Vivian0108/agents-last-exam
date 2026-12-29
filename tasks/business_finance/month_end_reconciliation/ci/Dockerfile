FROM node:22.16.0-bookworm-slim AS node
FROM python:3.12-slim-bookworm

RUN apt-get update && apt-get install -y --no-install-recommends \
    bash ca-certificates curl gcc git libc6-dev linux-libc-dev procps sudo xvfb xauth x11-xserver-utils libx11-6 libxtst6 \
    libxrandr2 libxinerama1 libxcursor1 libxi6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx \
    && useradd --create-home --uid 1000 user \
    && printf 'user ALL=(ALL) NOPASSWD:ALL\n' > /etc/sudoers.d/ale-user \
    && mkdir -p /opt/cua-server /opt/ale-run /media/user/data/agenthle /dockerstartup \
    && python -m venv /opt/cua-server/.venv \
    && /opt/cua-server/.venv/bin/pip install --no-cache-dir 'cua-computer-server==0.3.46' 'fastapi==0.143.3' \
    && python -m venv /opt/ale-run/.venv \
    && /opt/ale-run/.venv/bin/pip install --no-cache-dir \
       'cua-bench==0.2.7' 'requests>=2.28' 'pydantic>=2' 'pyyaml>=6' 'aiohttp>=3.14.1,<4' \
    && chown -R user:user /opt/ale-run /home/user /media/user/data

COPY --chmod=755 tasks/business_finance/month_end_reconciliation/ci/entrypoint.sh /dockerstartup/entrypoint.sh
USER user
ENV HOME=/home/user DISPLAY=:0 CUA_TELEMETRY_ENABLED=false CUA_TELEMETRY_DISABLED=1
WORKDIR /home/user
ENTRYPOINT ["/dockerstartup/entrypoint.sh"]
