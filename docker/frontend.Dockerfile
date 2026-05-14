FROM node:20-alpine AS build
WORKDIR /app

RUN corepack enable && corepack prepare pnpm@9.4.0 --activate

COPY frontend/package.json frontend/pnpm-lock.yaml* /app/
RUN pnpm install --frozen-lockfile || pnpm install

COPY frontend /app
RUN pnpm build

FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY docker/nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
