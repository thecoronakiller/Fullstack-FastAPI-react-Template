# Stage 1: Base dependencies (runs as non-root `node` user)
FROM node:22-alpine AS deps

WORKDIR /app
RUN chown node:node /app
USER node

COPY --chown=node:node package*.json ./
RUN npm ci --no-audit --no-fund

# Stage 2: Development server (Vite HMR, non-root)
FROM deps AS development

COPY --chown=node:node . .

EXPOSE 5173

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:5173/ || exit 1

CMD ["npm", "run", "dev"]

# Stage 3: Production build
FROM deps AS builder

COPY --chown=node:node . .
RUN npm run build

# Stage 4: Production static runtime (unprivileged Nginx on port 8080)
FROM nginxinc/nginx-unprivileged:1.27-alpine AS production

COPY --chown=nginx:nginx nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder --chown=nginx:nginx /app/dist /usr/share/nginx/html

EXPOSE 8080

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:8080/healthz || exit 1
