FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="analytics-service"
WORKDIR /app
COPY app.py .
EXPOSE 8009
ENV PORT=8009
ENV DB_HOST=analytics-db
CMD ["python", "app.py"]
