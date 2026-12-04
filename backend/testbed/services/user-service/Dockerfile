FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="user-service"
WORKDIR /app
COPY app.py .
EXPOSE 8004
ENV PORT=8004
ENV DB_HOST=users-db
CMD ["python", "app.py"]
