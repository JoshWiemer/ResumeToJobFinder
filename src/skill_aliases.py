"""Canonical skill names and their matching aliases.

Dictionary keys are the names returned by the extractor and stored in
the database. Values are alternative spellings or names to recognize.

The canonical name itself is automatically included by SkillExtractor.
"""

SKILL_ALIASES: dict[str, list[str]] = {
    # Programming languages
    "Python": [
        "Python3",
        "Python 3",
    ],
    "Java": [],
    "JavaScript": [
        "Java Script",
        "JS",
    ],
    "TypeScript": [
        "Type Script",
    ],
    "C": [],
    "C++": [
        "CPP",
    ],
    "C#": [
        "C Sharp",
        "CSharp",
    ],
    "Go": [
        "Golang",
    ],
    "Rust": [],
    "PHP": [],
    "Ruby": [],
    "Swift": [],
    "Kotlin": [],
    "R": [],
    "Bash": [
        "Bash scripting",
    ],
    "PowerShell": [],

    # Web development
    "HTML": [
        "HTML5",
        "HTML 5",
    ],
    "CSS": [
        "CSS3",
        "CSS 3",
    ],
    "React": [
        "React.js",
        "ReactJS",
    ],
    "Angular": [
        "AngularJS",
        "Angular.js",
    ],
    "Vue": [
        "Vue.js",
        "VueJS",
    ],
    "Node.js": [
        "NodeJS",
        "Node JS",
    ],
    "Express.js": [
        "ExpressJS",
        "Express JS",
    ],
    "Next.js": [
        "NextJS",
        "Next JS",
    ],
    "Django": [],
    "Flask": [],
    "FastAPI": [
        "Fast API",
    ],
    "Spring Boot": [
        "SpringBoot",
    ],
    ".NET": [
        "DotNet",
        "Dot Net",
        ".NET Core",
        "ASP.NET",
        "ASP.NET Core",
    ],
    "REST APIs": [
        "REST API",
        "RESTful API",
        "RESTful APIs",
        "RESTful services",
    ],
    "GraphQL": [],

    # Databases and data storage
    "SQL": [
        "Structured Query Language",
    ],
    "MySQL": [
        "My SQL",
    ],
    "PostgreSQL": [
        "Postgres",
        "Postgre SQL",
    ],
    "SQLite": [
        "SQLite3",
    ],
    "Microsoft SQL Server": [
        "MS SQL Server",
        "MSSQL",
        "SQL Server",
    ],
    "MongoDB": [
        "Mongo DB",
    ],
    "Redis": [],
    "NoSQL": [
        "No SQL",
    ],

    # Data analysis and machine learning
    "Pandas": [],
    "NumPy": [
        "Num Py",
    ],
    "SciPy": [],
    "Matplotlib": [],
    "Seaborn": [],
    "Scikit-learn": [
        "Scikit Learn",
        "Sklearn",
    ],
    "TensorFlow": [
        "Tensor Flow",
    ],
    "PyTorch": [
        "Py Torch",
    ],
    "Machine Learning": [],
    "Deep Learning": [],
    "Natural Language Processing": [
        "NLP",
    ],
    "Computer Vision": [],
    "Data Analysis": [
        "Data Analytics",
    ],
    "Data Visualization": [
        "Data Visualisation",
    ],
    "Power BI": [
        "PowerBI",
    ],
    "Tableau": [],
    "Microsoft Excel": [
        "MS Excel",
        "Excel",
    ],
    "Apache Spark": [
        "PySpark",
    ],
    "ETL": [
        "Extract Transform Load",
        "Extract, Transform, Load",
    ],

    # Cloud and infrastructure
    "AWS": [
        "Amazon Web Services",
    ],
    "Microsoft Azure": [
        "Azure",
    ],
    "Google Cloud": [
        "Google Cloud Platform",
        "GCP",
    ],
    "Docker": [],
    "Kubernetes": [
        "K8s",
    ],
    "Terraform": [],
    "Ansible": [],
    "Linux": [],
    "Unix": [],
    "CI/CD": [
        "CI CD",
        "Continuous Integration",
        "Continuous Delivery",
        "Continuous Deployment",
    ],
    "GitHub Actions": [],
    "Jenkins": [],

    # Development tools
    "Git": [],
    "GitHub": [
        "Git Hub",
    ],
    "GitLab": [
        "Git Lab",
    ],
    "Bitbucket": [],
    "Visual Studio Code": [
        "VS Code",
        "VSCode",
    ],
    "Visual Studio": [],
    "IntelliJ IDEA": [
        "IntelliJ",
    ],
    "Jupyter": [
        "Jupyter Notebook",
        "JupyterLab",
    ],
    "Postman": [],
    "Jira": [],

    # Testing
    "Unit Testing": [
        "Unit Tests",
        "Unit Test",
    ],
    "Integration Testing": [
        "Integration Tests",
    ],
    "Test Automation": [
        "Automated Testing",
        "Automation Testing",
    ],
    "Pytest": [
        "Py Test",
    ],
    "JUnit": [
        "JUnit5",
        "JUnit 5",
    ],
    "Selenium": [],
    "Cypress": [],
    "Playwright": [],

    # Software development concepts
    "Object-Oriented Programming": [
        "Object Oriented Programming",
        "OOP",
    ],
    "Data Structures": [
        "Data Structure",
    ],
    "Algorithms": [
        "Algorithm Design",
    ],
    "Agile": [],
    "Scrum": [],
    "Version Control": [
        "Source Control",
    ],

    # Desktop development
    "Tkinter": [
        "Tkinter GUI",
    ],
    "ttkbootstrap": [],

    # Security and networking
    "Cybersecurity": [
        "Cyber Security",
    ],
    "Network Security": [],
    "TCP/IP": [
        "TCP IP",
    ],
    "DNS": [
        "Domain Name System",
    ],
    "OAuth": [
        "OAuth2",
        "OAuth 2.0",
    ],
}