FROM python:3.12-slim
LABEL maintainer="quickbite-platform@example.com"
LABEL app="quickbite"
LABEL component="api-gateway"

WORKDIR /app
COPY app.py .

EXPOSE 8000

ENV PORT=8000
ENV ORDER_SERVICE_URL=http://order-service:8001
ENV USER_SERVICE_URL=http://user-service:8004
ENV RESTAURANT_SERVICE_URL=http://restaurant-service:8002
ENV MENU_SERVICE_URL=http://menu-service:8003

CMD ["python", "app.py"]
