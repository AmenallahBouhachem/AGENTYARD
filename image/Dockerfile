# What the agent finds in its sandbox. It has no network, so everything it may need is in here.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76
RUN apt-get update \
    && apt-get install -y --no-install-recommends file git jq procps tree unzip zip \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements.txt && rm /tmp/requirements.txt
COPY --from=registry.k8s.io/agent-sandbox/sandboxd:v1.0.15@sha256:07c096f2a246ed9ecac7af3311d6fe9d50faf3a9e654645abf1cbcce94fb471d \
    /usr/local/bin/sandboxd /usr/local/bin/sandboxd
ENV HOME=/tmp PYTHONDONTWRITEBYTECODE=1
RUN mkdir /workspace && chown 1000:1000 /workspace
WORKDIR /workspace
USER 1000
EXPOSE 8080 9090
ENTRYPOINT ["/usr/local/bin/sandboxd", "--root-dir=/workspace"]
