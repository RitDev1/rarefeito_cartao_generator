FROM mcr.microsoft.com/playwright/python:v1.40.0-jammy

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV FLASK_ENV=production
ENV PORT=8000
# Force Playwright to use the browsers installed by the image
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

WORKDIR /app

# Install dependencies first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Ensure playwright browsers are correctly installed
RUN playwright install chromium
RUN playwright install-deps

# Copy the rest of the application
COPY . .

# Expose port
EXPOSE 8000

# Start Gunicorn (1 worker, 4 threads is a good balance for memory vs concurrency)
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "1", "--threads", "4", "--timeout", "120", "--access-logfile", "-", "app:app"]
