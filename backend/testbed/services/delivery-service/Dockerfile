FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="delivery-service"
WORKDIR /app
COPY app.py .
EXPOSE 8007
ENV PORT=8007
ENV RIDER_SERVICE_URL=http://rider-service:8008
CMD ["python", "app.py"]
