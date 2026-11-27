FROM node:22-alpine

WORKDIR /app

COPY frontend/package.json frontend/package-lock.json* /app/
RUN npm install --no-audit --no-fund

COPY frontend /app
RUN npm run build

EXPOSE 3000
CMD ["npm", "run", "start"]
