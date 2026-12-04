FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="rider-service"
WORKDIR /app
COPY app.py .
EXPOSE 8008
ENV PORT=8008
ENV DB_HOST=riders-db
CMD ["python", "app.py"]
