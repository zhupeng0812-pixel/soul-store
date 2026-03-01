FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制源码
COPY . .

# 数据目录（SQLite 持久化）
RUN mkdir -p /data

EXPOSE 8080

CMD ["python", "main.py"]
