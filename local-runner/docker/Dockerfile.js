# DevPilot Phase 9 JavaScript/TypeScript analysis & testing image.
# Base image pinned by verified multi-arch manifest digest (Docker Hub: node:20-alpine).
#
# Note on project dependencies:
# This image installs the test/lint runner executables only. Target repository
# dependencies (e.g., node_modules) must be prepared before mounting the
# workspace read-only into this container; --network none intentionally blocks
# runtime npm installs.
FROM node:20-alpine@sha256:fb4cd12c85ee03686f6af5362a0b0d56d50c58a04632e6c0fb8363f609372293

ENV HOME=/tmp

# node:20-alpine already includes the non-root 'node' user at uid/gid 1000:1000.
RUN npm install --global --no-audit --no-fund \
    eslint@9.17.0 \
    vitest@2.1.8 \
    && npm cache clean --force

COPY docker/eslint.config.mjs /opt/eslint.config.mjs
RUN chmod 444 /opt/eslint.config.mjs

USER 1000:1000
WORKDIR /workspace
