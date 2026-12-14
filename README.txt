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
3. Set up the MySQL database by following MYSQL_SETUP.txt to:
   - Create the resume_job_matcher database and tables (postings,
     posting_skills, source_sync_status).
   - Create the job_matcher application account.
   - Save JOB_DB_USER and JOB_DB_PASSWORD as environment variables
     (optional defaults: JOB_DB_HOST=127.0.0.1, JOB_DB_PORT=3306,
     JOB_DB_NAME=resume_job_matcher).

Running the Application
-----------------------
Keep MySQL Server running, then from the project directory:

1. Download and synchronize jobs:
       python src/sync_jobs.py
   Run this again whenever you want to refresh stored jobs.

2. Start the desktop application:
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

    docker run --rm resume-job-finder:latest pytest -v

Run src/sync_jobs.py inside the container against your host MySQL server
(if connecting via host.docker.internal, ensure your MySQL user allows
connections from % or Docker's subnet in addition to localhost):

    docker run --rm ^
      -e JOB_DB_HOST=host.docker.internal ^
      -e JOB_DB_PORT=3306 ^
      -e JOB_DB_NAME=resume_job_matcher ^
      -e JOB_DB_USER=job_matcher ^
      -e JOB_DB_PASSWORD=your_password ^
      resume-job-finder:latest
