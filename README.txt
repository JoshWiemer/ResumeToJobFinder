Resume-to-Job Finder
====================

A Python desktop application that compares skills from a text-based PDF
resume with job postings collected from Remotive and Jobicy. It displays
up to five positive matches, skill-coverage percentages, shared skills,
missing skills, and links to the original listings.

Requirements
------------
- Python 3.10 or later
- MySQL Server 8.0 (and MySQL Workbench for initial setup)
- Internet access to install dependencies, synchronize jobs, and open listings
- A text-based PDF resume

Environment Setup
-----------------
1. Clone or download the project and open a terminal in the project folder.
2. Install dependencies:
       python -m pip install -r requirements.txt
3. Set up the MySQL database by following MYSQL_SETUP.txt:
   - Create the resume_job_matcher database and tables (postings,
     posting_skills, source_sync_status).
   - Create your own local job_matcher MySQL account and password.
   - See MYSQL_SETUP.txt for the full SQL script and verification steps.
4. Set your own local JOB_DB_USER and JOB_DB_PASSWORD environment variables
   (no credentials are stored in the repository or Docker image; commands
   using $env:JOB_DB_USER / $env:JOB_DB_PASSWORD read only from your local
   machine):

   - Windows (Persistent - recommended for future sessions; also detailed
     in MYSQL_SETUP.txt):
     1. Open Start -> search "Edit environment variables for your account".
     2. Under User variables, click New and add:
            JOB_DB_USER     = job_matcher
            JOB_DB_PASSWORD = <your_mysql_password>
     3. Save, then close and reopen PowerShell.

   - Windows PowerShell (Current terminal session only):
         $env:JOB_DB_USER = "job_matcher"
         $env:JOB_DB_PASSWORD = "<your_mysql_password>"

   - macOS / Linux (Current terminal session, or add to ~/.zshrc / ~/.bashrc):
         export JOB_DB_USER="job_matcher"
         export JOB_DB_PASSWORD="<your_mysql_password>"

   Optional defaults used automatically by the app if unset:
       JOB_DB_HOST=127.0.0.1
       JOB_DB_PORT=3306
       JOB_DB_NAME=resume_job_matcher

Running the Application
-----------------------
Keep MySQL Server running (see MYSQL_SETUP.txt if you have not configured
the database yet), then from the project directory:

1. Download and synchronize jobs:
       python src/sync_jobs.py
   Run this again whenever you want to refresh stored jobs.

2. Start the desktop application (local Python runs natively with no
   X server needed):
       python src/desktop_app.py

3. Find matches: click the resume-selection card, select a text-based PDF
   resume, select a match to inspect shared and missing skills, and click
   Open Original Listing to view the posting in your browser.

Running the Test Suite
----------------------
Run all unit and mock-based tests with pytest from the project root
(pytest.ini configures pythonpath = src; no live MySQL server or API
calls are required):

    python -m pytest -v

To include statement and branch coverage:

    python -m pytest --cov=src --cov-branch --cov-report=term-missing

Docker Commands
---------------
Build the Docker image:

    docker build -t resume-job-finder:latest .

Run the test suite inside the container:

    docker run --rm resume-job-finder:latest python -m pytest -v

Run src/sync_jobs.py inside the container against your host MySQL server
(requires local MySQL setup per MYSQL_SETUP.txt; PowerShell syntax using
your local $env variables):

    docker run --rm `
      -e JOB_DB_HOST=host.docker.internal `
      -e JOB_DB_PORT=3306 `
      -e JOB_DB_NAME=resume_job_matcher `
      -e JOB_DB_USER=$env:JOB_DB_USER `
      -e JOB_DB_PASSWORD=$env:JOB_DB_PASSWORD `
      resume-job-finder:latest

Run the desktop GUI (src/desktop_app.py) from inside Docker:
    Local Python users do NOT need an X server. If you want to launch the
    Tkinter GUI from inside the Linux Docker container on Windows, macOS,
    or headless Linux, follow XServerGuide.txt to start an X server and
    run the container with DISPLAY configured.
