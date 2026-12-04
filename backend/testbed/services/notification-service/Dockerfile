FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="notification-service"
WORKDIR /app
COPY app.py .
EXPOSE 8006
ENV PORT=8006

CMD ["python", "app.py"]
