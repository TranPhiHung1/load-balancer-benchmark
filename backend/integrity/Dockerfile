ARG BASE
FROM ${BASE}
COPY integrity/package*.json ./integrity/
RUN npm ci --prefix integrity --omit=dev --ignore-scripts --no-audit --no-fund
ARG SERVICE
COPY ${SERVICE}/server.js ./server.js
COPY integrity/index.js ./integrity/
