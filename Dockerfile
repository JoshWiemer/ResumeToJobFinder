FROM python:3.12-slim

WORKDIR /app

# Install Tkinter support for src/desktop_app.py (when run with X11/Xvfb)
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3-tk \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first so dependency installation is cached
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source, tests, and documentation
COPY . .

# Default command runs the job sync service; override with pytest -v or src/desktop_app.py
CMD ["python", "src/sync_jobs.py"]
