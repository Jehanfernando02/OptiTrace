FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="menu-service"
WORKDIR /app
COPY app.py .
EXPOSE 8003
ENV PORT=8003
ENV DB_HOST=menu-db
CMD ["python", "app.py"]
