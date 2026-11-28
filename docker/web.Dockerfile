FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
COPY apps/mobile/package.json apps/mobile/package.json
RUN npm ci --no-audit --no-fund

COPY apps/mobile apps/mobile
WORKDIR /app/apps/mobile
ENV EXPO_PUBLIC_SAME_ORIGIN=true
ENV EXPO_NO_TELEMETRY=1
RUN npx expo export --platform web

FROM nginx:alpine
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/apps/mobile/dist/ /usr/share/nginx/html/
EXPOSE 3000
