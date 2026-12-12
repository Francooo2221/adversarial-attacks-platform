FROM python:3.11-slim
WORKDIR /app
RUN mkdir -p /shared && chmod 777 /shared
COPY requirements.txt .
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
RUN pip install --default-timeout=1000 --no-cache-dir --index-url ${TORCH_INDEX_URL} torch torchvision
RUN pip install --default-timeout=1000 --no-cache-dir -r requirements.txt
COPY . .
CMD ["dramatiq", "worker", "--processes", "1", "--threads", "1"]
