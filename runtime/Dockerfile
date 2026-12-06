# Owner must explicitly select and review versions before building.
ARG NODE_IMAGE=node:22-bookworm-slim
ARG OLLAMA_IMAGE=ollama/ollama:latest
FROM ${NODE_IMAGE} AS node
FROM ${OLLAMA_IMAGE}
USER root
ARG OPENCODE_VERSION
ARG KILO_VERSION
COPY --from=node /usr/local/ /usr/local/
RUN test -n "$OPENCODE_VERSION" && test -n "$KILO_VERSION" && \
    apt-get update && apt-get install -y --no-install-recommends git diffutils curl ca-certificates && \
    rm -rf /var/lib/apt/lists/* && \
    npm install -g "opencode-ai@$OPENCODE_VERSION" "@kilocode/cli@$KILO_VERSION"
COPY runner.sh /usr/local/bin/agent-os-runner
RUN chmod 755 /usr/local/bin/agent-os-runner
USER 1000:1000
ENTRYPOINT ["/usr/local/bin/agent-os-runner"]
