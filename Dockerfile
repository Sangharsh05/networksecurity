FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt setup.py ./
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY . .
ENV DATA_SOURCE=local
EXPOSE 8000
CMD ["python", "app.py"]
