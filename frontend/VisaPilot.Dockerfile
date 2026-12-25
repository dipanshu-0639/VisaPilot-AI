FROM node:24-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --include=dev --no-audit --no-fund
COPY index.html tsconfig.json vite.config.ts preview.visapilot.mjs ./
COPY src ./src
RUN npm run build
RUN mkdir -p /app/node_modules/.vite-temp && chown node:node /app/node_modules/.vite-temp
USER node
EXPOSE 5173
CMD ["node", "node_modules/vite/bin/vite.js", "preview", "--config", "preview.visapilot.mjs"]

