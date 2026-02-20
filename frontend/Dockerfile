FROM node:20-slim AS deps
WORKDIR /app
COPY package.json .
RUN npm install --legacy-peer-deps

FROM node:20-slim AS runner
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
EXPOSE 3000
CMD ["npx", "next", "dev", "--port", "3000"]
