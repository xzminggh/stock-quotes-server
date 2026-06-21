FROM python:3.9-slim

WORKDIR /app

# 复制所有文件
COPY . /app/

# 暴露端口（Render会自动设置PORT环境变量）
EXPOSE 8082

# 启动服务器
CMD ["python", "stock_server_kline.py"]
