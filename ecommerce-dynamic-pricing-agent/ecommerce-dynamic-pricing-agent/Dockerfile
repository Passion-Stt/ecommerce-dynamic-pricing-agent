FROM python:3.10-slim

WORKDIR /app

# Install system deps for Playwright
RUN apt-get update && apt-get install -y \
    wget gnupg libgconf-2-4 libxss1 libnss3 libasound2 \
    libxtst6 libgtk-3-0 libgbm-dev libx11-xcb1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Install browser binaries for Playwright
RUN playwright install chromium
RUN playwright install-deps chromium

COPY . .

ENV PYTHONPATH=/app

CMD ["python", "-m", "src.main"]
