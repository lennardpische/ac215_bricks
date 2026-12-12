# frontend-app container: the BrickedUp web page as static files served by nginx.
# Stage 1 builds them with Node (npm ci from the committed lock file); stage 2 is a small nginx image with only the
# built files, no Node. At startup nginx listens on $PORT (Cloud Run sets it; 8080 by default) and
# docker-entrypoint.d/40-brickedup-config.sh writes /config.js from $API_BASE_URL, so one image works anywhere.
# Build with compose (it supplies the `engine` build context), or by hand from the repo root:
#   docker build --build-context engine=src/compiler/studio/engine -t frontend-app src/frontend-app
FROM node:20.18.1-alpine AS build
WORKDIR /app
# Dependencies first, so this layer is cached when only the app's code changes.
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund
# Brick Studio's part catalogue and compiler (the building manual's parts list and Rebrickable export), from the
# compiler (the `engine` build context = src/compiler/studio/engine). They go to /compiler/studio/engine so
# vite.config.js's ../compiler/studio/engine resolves from /app as it does in the repo.
COPY --from=engine parts.js compile.js /compiler/studio/engine/
COPY index.html vite.config.js ./
COPY public/ public/
COPY src/ src/
# The tests run in the build: an image with failing tests is never produced (so `make build` and Cloud Build both
# check them). They need no browser or GPU.
RUN npm test && npm run build

FROM nginx:1.27.3-alpine
# The official image renders /etc/nginx/templates/*.template into conf.d with envsubst at startup (for $PORT) and
# runs every script in /docker-entrypoint.d/ before nginx starts (for config.js).
COPY nginx/default.conf.template /etc/nginx/templates/default.conf.template
COPY nginx/40-brickedup-config.sh /docker-entrypoint.d/40-brickedup-config.sh
COPY --from=build /app/dist /usr/share/nginx/html
ENV PORT=8080 API_BASE_URL=http://localhost:8000
EXPOSE 8080
