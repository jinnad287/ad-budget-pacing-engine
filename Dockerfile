FROM node:22-alpine AS build
WORKDIR /app
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/angular.json frontend/tsconfig.json ./
COPY frontend/src src
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY db db
COPY mock-ads-api mock-ads-api
COPY --from=build /app/dist/adpulse/browser frontend/dist/adpulse/browser
COPY cloud-start.sh .
CMD ["sh","cloud-start.sh"]
