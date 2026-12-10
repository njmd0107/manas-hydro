FROM python:3.12-slim

WORKDIR /app
COPY *.py ./
COPY stations.csv ./
COPY static ./static

ENV PORT=8000 TZ=Asia/Shanghai
EXPOSE 8000

CMD ["python", "app.py"]
