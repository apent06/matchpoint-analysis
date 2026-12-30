FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MATCHPOINT_HOST=0.0.0.0
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m analyst && mkdir -p data && chown -R analyst:analyst data
USER analyst
EXPOSE 8001
CMD ["python","run.py"]
