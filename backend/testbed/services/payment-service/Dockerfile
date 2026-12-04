FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="payment-service"
WORKDIR /app
COPY app.py .
EXPOSE 8005
ENV PORT=8005
ENV DB_HOST=payments-db
ENV DB_PORT=5432
ENV PAYMENT_GATEWAY_URL=https://gateway.stripe.example.com
CMD ["python", "app.py"]
