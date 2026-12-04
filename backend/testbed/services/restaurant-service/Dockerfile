FROM python:3.12-slim
LABEL app="quickbite"
LABEL component="restaurant-service"
WORKDIR /app
COPY app.py .
EXPOSE 8002
ENV PORT=8002
ENV DB_HOST=restaurant-db
ENV CACHE_HOST=redis
ENV ANALYTICS_SERVICE_URL=http://analytics-service:8009
CMD ["python", "app.py"]
