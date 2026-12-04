FROM python:3.12-slim
LABEL maintainer="quickbite-platform@example.com"
LABEL app="quickbite"
LABEL component="order-service"

WORKDIR /app
COPY app.py .

EXPOSE 8001

ENV PORT=8001
ENV PAYMENT_SERVICE_URL=http://payment-service:8005
ENV NOTIFICATION_SERVICE_URL=http://notification-service:8006
ENV DELIVERY_SERVICE_URL=http://delivery-service:8007
ENV MENU_SERVICE_URL=http://menu-service:8003
ENV DB_HOST=orders-db
ENV DB_PORT=5432

CMD ["python", "app.py"]
