FROM python:3.12-slim
WORKDIR /app
COPY server.py providers.py .
ENV HOST=0.0.0.0
EXPOSE 9000
CMD ["python", "-u", "server.py"]