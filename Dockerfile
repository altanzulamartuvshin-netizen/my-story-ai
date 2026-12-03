FROM python:3.13-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock
COPY . .
RUN useradd --create-home --uid 10001 story && mkdir /app/data && chown story:story /app/data
USER story
ENV STORY_ENABLE_AI=0 STORY_DATA_DIR=/app/data PYTHONDONTWRITEBYTECODE=1
CMD ["python","studio.py","--port","8770"]
