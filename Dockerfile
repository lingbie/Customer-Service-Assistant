FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制项目文件
COPY . .

# 创建必要目录
RUN mkdir -p storage/sessions storage/chroma_db logs knowledge

EXPOSE 5000

CMD ["python", "main.py", "--mode", "web"]
