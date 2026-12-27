# Build from the filtered archive produced by lab.py. No host checkout or .env.
FROM node:24-alpine
WORKDIR /game
ENV CHECKPOINT_DISABLE=1 PRISMA_HIDE_UPDATE_MESSAGE=1
COPY package.json package-lock.json tsconfig.json ./
COPY apps/api/package.json apps/api/
COPY apps/web/package.json apps/web/
COPY apps/discord-bot/package.json apps/discord-bot/
COPY packages/database/package.json packages/database/
COPY packages/shared/package.json packages/shared/
COPY packages/game-engine/package.json packages/game-engine/
RUN npm ci --ignore-scripts --no-fund --no-audit --include=dev
COPY packages packages
COPY apps/api apps/api
RUN npm run build:api
