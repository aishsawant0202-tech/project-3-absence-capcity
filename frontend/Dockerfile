# Frontend image (Member 3, Sprint 3, US-S3-05)
# Stage 1 builds the React app; stage 2 serves the static files with nginx and forwards /api
# to the backend, so the browser talks to one address and no CORS is needed.
# BACKEND_URL (environment variable) = where nginx finds the backend, e.g. http://backend:8000.

# ---------- Stage 1: build ----------
FROM node:20-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

# ---------- Stage 2: serve ----------
FROM nginx:1.27-alpine
# nginx fills ${BACKEND_URL} into the template when the container starts
COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=build /app/dist /usr/share/nginx/html
ENV BACKEND_URL=http://backend:8000
EXPOSE 80
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1