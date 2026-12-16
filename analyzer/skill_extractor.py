"""Skill extraction from a curated, transparent skill dictionary.

Each skill has a display name, a kind (technical or soft), a category, and a
list of aliases. Matching is case-insensitive and uses word boundaries. Longer
aliases are matched first, so "React Native" does not also count as "React".
No machine-learning model is used here, so the result is fully explainable.
"""

from __future__ import annotations

import re
from functools import lru_cache

# (display name, category, aliases)
TECHNICAL_SKILLS = [
    # Programming languages
    ("Python", "Programming", ["python"]),
    ("Java", "Programming", ["java"]),
    ("JavaScript", "Programming", ["javascript", "java script", "js"]),
    ("TypeScript", "Programming", ["typescript", "type script"]),
    ("C++", "Programming", ["c++"]),
    ("C#", "Programming", ["c#"]),
    ("PHP", "Programming", ["php"]),
    ("Ruby", "Programming", ["ruby"]),
    ("Go", "Programming", ["golang", "go programming", "go language"]),
    ("Rust", "Programming", ["rust"]),
    ("Kotlin", "Programming", ["kotlin"]),
    ("Swift", "Programming", ["swift"]),
    ("SQL", "Programming", ["sql"]),
    ("Bash", "Programming", ["bash", "shell scripting", "shell script"]),
    ("R", "Programming", ["r programming", "r language"]),
    ("Scala", "Programming", ["scala"]),
    ("Dart", "Programming", ["dart"]),
    ("MATLAB", "Programming", ["matlab"]),
    ("Perl", "Programming", ["perl"]),
    ("VBA", "Programming", ["vba", "visual basic for applications"]),
    # Web development
    ("HTML", "Web Development", ["html", "html5"]),
    ("CSS", "Web Development", ["css", "css3"]),
    ("React", "Web Development", ["react", "react.js", "reactjs"]),
    ("Angular", "Web Development", ["angular", "angular.js", "angularjs"]),
    ("Vue.js", "Web Development", ["vue.js", "vuejs", "vue"]),
    ("Next.js", "Web Development", ["next.js", "nextjs"]),
    ("Tailwind CSS", "Web Development", ["tailwind css", "tailwindcss", "tailwind"]),
    ("Bootstrap", "Web Development", ["bootstrap"]),
    ("Redux", "Web Development", ["redux"]),
    ("Sass", "Web Development", ["sass", "scss"]),
    ("jQuery", "Web Development", ["jquery"]),
    ("Node.js", "Web Development", ["node.js", "nodejs"]),
    ("Express.js", "Web Development", ["express.js", "expressjs"]),
    ("Django", "Web Development", ["django"]),
    ("Flask", "Web Development", ["flask"]),
    ("FastAPI", "Web Development", ["fastapi"]),
    ("Spring Boot", "Web Development", ["spring boot", "springboot"]),
    ("REST API", "Web Development", ["rest api", "rest apis", "restful api", "restful apis"]),
    ("GraphQL", "Web Development", ["graphql"]),
    ("ASP.NET", "Web Development", ["asp.net", "asp.net core", ".net core"]),
    ("Laravel", "Web Development", ["laravel"]),
    ("WordPress", "Web Development", ["wordpress"]),
    ("WebSocket", "Web Development", ["websocket", "websockets"]),
    ("Microservices", "Web Development", ["microservices", "microservice"]),
    # Data and analytics
    ("Microsoft Excel", "Data & Analytics", ["microsoft excel", "ms excel", "excel"]),
    ("Power BI", "Data & Analytics", ["power bi", "powerbi"]),
    ("Tableau", "Data & Analytics", ["tableau"]),
    ("Data Analysis", "Data & Analytics", ["data analysis", "data analytics"]),
    ("Data Visualization", "Data & Analytics", ["data visualization", "data visualisation", "data viz"]),
    ("Data Science", "Data & Analytics", ["data science"]),
    ("Pandas", "Data & Analytics", ["pandas"]),
    ("NumPy", "Data & Analytics", ["numpy"]),
    ("Statistics", "Data & Analytics", ["statistics", "statistical analysis", "statistical modeling", "statistical modelling"]),
    ("Matplotlib", "Data & Analytics", ["matplotlib"]),
    ("Seaborn", "Data & Analytics", ["seaborn"]),
    ("Apache Spark", "Data & Analytics", ["apache spark", "pyspark", "spark"]),
    ("Hadoop", "Data & Analytics", ["hadoop"]),
    ("Big Data", "Data & Analytics", ["big data"]),
    ("ETL", "Data & Analytics", ["etl", "extract transform load"]),
    ("Data Warehousing", "Data & Analytics", ["data warehousing", "data warehouse"]),
    ("Data Modeling", "Data & Analytics", ["data modeling", "data modelling", "dimensional modeling", "dimensional modelling"]),
    ("A/B Testing", "Data & Analytics", ["a/b testing", "ab testing"]),
    ("Google Analytics", "Data & Analytics", ["google analytics"]),
    ("Looker", "Data & Analytics", ["looker", "looker studio"]),
    ("Snowflake", "Data & Analytics", ["snowflake"]),
    ("Apache Airflow", "Data & Analytics", ["apache airflow", "airflow"]),
    ("dbt", "Data & Analytics", ["dbt"]),
    ("Business Intelligence", "Data & Analytics", ["business intelligence"]),
    ("Forecasting", "Data & Analytics", ["forecasting", "demand forecasting"]),
    ("Microsoft Office", "Data & Analytics", ["microsoft office", "ms office"]),
    # AI and machine learning
    ("Machine Learning", "AI & Machine Learning", ["machine learning", "ml"]),
    ("Deep Learning", "AI & Machine Learning", ["deep learning"]),
    ("Natural Language Processing", "AI & Machine Learning", ["natural language processing", "nlp"]),
    ("Computer Vision", "AI & Machine Learning", ["computer vision"]),
    ("Scikit-learn", "AI & Machine Learning", ["scikit-learn", "scikit learn", "sklearn"]),
    ("TensorFlow", "AI & Machine Learning", ["tensorflow", "tensor flow"]),
    ("PyTorch", "AI & Machine Learning", ["pytorch"]),
    ("Keras", "AI & Machine Learning", ["keras"]),
    ("OpenCV", "AI & Machine Learning", ["opencv"]),
    ("Generative AI", "AI & Machine Learning", ["generative ai", "genai", "gen ai"]),
    ("Large Language Models", "AI & Machine Learning", ["large language models", "large language model", "llms", "llm"]),
    ("Prompt Engineering", "AI & Machine Learning", ["prompt engineering"]),
    ("MLOps", "AI & Machine Learning", ["mlops"]),
    ("Hugging Face", "AI & Machine Learning", ["hugging face", "huggingface"]),
    ("LangChain", "AI & Machine Learning", ["langchain"]),
    ("Artificial Intelligence", "AI & Machine Learning", ["artificial intelligence"]),
    ("Data Mining", "AI & Machine Learning", ["data mining"]),
    ("Recommendation Systems", "AI & Machine Learning", ["recommendation systems", "recommender systems"]),
    ("Time Series Analysis", "AI & Machine Learning", ["time series analysis", "time series"]),
    ("Feature Engineering", "AI & Machine Learning", ["feature engineering"]),
    # Databases
    ("MySQL", "Databases", ["mysql"]),
    ("PostgreSQL", "Databases", ["postgresql", "postgres"]),
    ("MongoDB", "Databases", ["mongodb", "mongo db"]),
    ("SQLite", "Databases", ["sqlite"]),
    ("Redis", "Databases", ["redis"]),
    ("Oracle Database", "Databases", ["oracle database", "oracle db"]),
    ("Firebase", "Databases", ["firebase"]),
    ("DynamoDB", "Databases", ["dynamodb", "amazon dynamodb"]),
    ("Microsoft SQL Server", "Databases", ["microsoft sql server", "sql server", "mssql"]),
    ("Elasticsearch", "Databases", ["elasticsearch"]),
    ("Cassandra", "Databases", ["cassandra"]),
    ("NoSQL", "Databases", ["nosql"]),
    # Cloud and DevOps
    ("AWS", "Cloud & DevOps", ["aws", "amazon web services"]),
    ("Microsoft Azure", "Cloud & DevOps", ["microsoft azure", "azure"]),
    ("Google Cloud", "Cloud & DevOps", ["google cloud", "google cloud platform", "gcp"]),
    ("Docker", "Cloud & DevOps", ["docker"]),
    ("Kubernetes", "Cloud & DevOps", ["kubernetes", "k8s"]),
    ("Jenkins", "Cloud & DevOps", ["jenkins"]),
    ("Git", "Cloud & DevOps", ["git"]),
    ("GitHub", "Cloud & DevOps", ["github"]),
    ("GitLab", "Cloud & DevOps", ["gitlab"]),
    ("Linux", "Cloud & DevOps", ["linux", "unix"]),
    ("CI/CD", "Cloud & DevOps", ["ci/cd", "cicd", "continuous integration", "continuous delivery", "continuous deployment"]),
    ("Terraform", "Cloud & DevOps", ["terraform"]),
    ("Ansible", "Cloud & DevOps", ["ansible"]),
    ("Nginx", "Cloud & DevOps", ["nginx"]),
    ("DevOps", "Cloud & DevOps", ["devops"]),
    ("Apache Kafka", "Cloud & DevOps", ["apache kafka", "kafka"]),
    ("Cloud Computing", "Cloud & DevOps", ["cloud computing"]),
    ("Serverless", "Cloud & DevOps", ["serverless"]),
    ("Prometheus", "Cloud & DevOps", ["prometheus"]),
    ("Grafana", "Cloud & DevOps", ["grafana"]),
    # Mobile
    ("Android", "Mobile Development", ["android"]),
    ("iOS", "Mobile Development", ["ios", "ios development"]),
    ("Flutter", "Mobile Development", ["flutter"]),
    ("React Native", "Mobile Development", ["react native"]),
    ("Mobile App Development", "Mobile Development", ["mobile app development", "mobile application development"]),
    # Testing and quality
    ("Selenium", "Testing & QA", ["selenium"]),
    ("Jest", "Testing & QA", ["jest"]),
    ("Pytest", "Testing & QA", ["pytest"]),
    ("JUnit", "Testing & QA", ["junit"]),
    ("Cypress", "Testing & QA", ["cypress"]),
    ("Postman", "Testing & QA", ["postman"]),
    ("Unit Testing", "Testing & QA", ["unit testing", "unit tests"]),
    ("Manual Testing", "Testing & QA", ["manual testing"]),
    ("Test Automation", "Testing & QA", ["test automation", "automation testing", "automated testing"]),
    ("Quality Assurance", "Testing & QA", ["quality assurance", "qa"]),
    ("Test Cases", "Testing & QA", ["test cases", "test case development"]),
    # Security and systems
    ("Cybersecurity", "Security & Systems", ["cybersecurity", "cyber security"]),
    ("Ethical Hacking", "Security & Systems", ["ethical hacking"]),
    ("Penetration Testing", "Security & Systems", ["penetration testing", "pen testing"]),
    ("Networking", "Security & Systems", ["networking", "computer networking"]),
    ("Network Security", "Security & Systems", ["network security"]),
    ("Blockchain", "Security & Systems", ["blockchain"]),
    ("Solidity", "Security & Systems", ["solidity"]),
    ("IoT", "Security & Systems", ["iot", "internet of things"]),
    ("Embedded Systems", "Security & Systems", ["embedded systems", "embedded c"]),
    ("VLSI", "Security & Systems", ["vlsi"]),
    # Computer science fundamentals
    ("Data Structures & Algorithms", "Computer Science Fundamentals", ["data structures and algorithms", "data structures", "dsa"]),
    ("Object-Oriented Programming", "Computer Science Fundamentals", ["object-oriented programming", "object oriented programming", "oop"]),
    ("System Design", "Computer Science Fundamentals", ["system design", "distributed systems"]),
    # Design and product
    ("Figma", "Design & Product", ["figma"]),
    ("Adobe XD", "Design & Product", ["adobe xd"]),
    ("Photoshop", "Design & Product", ["photoshop", "adobe photoshop"]),
    ("UI/UX", "Design & Product", ["ui/ux", "ui ux", "user experience design", "user interface design", "ux design", "ui design"]),
    ("Graphic Design", "Design & Product", ["graphic design"]),
    ("Canva", "Design & Product", ["canva"]),
    ("Wireframing", "Design & Product", ["wireframing", "wireframes"]),
    ("Prototyping", "Design & Product", ["prototyping"]),
    ("Product Management", "Design & Product", ["product management"]),
    ("SEO", "Design & Product", ["seo", "search engine optimization"]),
    ("Content Marketing", "Design & Product", ["content marketing"]),
    ("Copywriting", "Design & Product", ["copywriting"]),
    # Business, tools, and engineering
    ("Salesforce", "Business & Tools", ["salesforce"]),
    ("SAP", "Business & Tools", ["sap"]),
    ("Tally", "Business & Tools", ["tally", "tally erp"]),
    ("QuickBooks", "Business & Tools", ["quickbooks"]),
    ("Project Management", "Business & Tools", ["project management"]),
    ("Microsoft Project", "Business & Tools", ["microsoft project", "ms project"]),
    ("CRM", "Business & Tools", ["crm", "customer relationship management"]),
    ("Supply Chain Management", "Business & Tools", ["supply chain management"]),
    ("Financial Analysis", "Business & Tools", ["financial analysis", "financial modeling", "financial modelling"]),
    ("Digital Marketing", "Business & Tools", ["digital marketing"]),
    ("Google Ads", "Business & Tools", ["google ads", "google adwords"]),
    ("Social Media Marketing", "Business & Tools", ["social media marketing"]),
    ("Agile", "Business & Tools", ["agile", "agile methodology", "agile methodologies"]),
    ("Scrum", "Business & Tools", ["scrum"]),
    ("Jira", "Business & Tools", ["jira"]),
    ("Confluence", "Business & Tools", ["confluence"]),
    ("AutoCAD", "Engineering & Manufacturing", ["autocad"]),
    ("SolidWorks", "Engineering & Manufacturing", ["solidworks"]),
    ("ANSYS", "Engineering & Manufacturing", ["ansys"]),
    ("LabVIEW", "Engineering & Manufacturing", ["labview"]),
    ("Arduino", "Engineering & Manufacturing", ["arduino"]),
    ("Raspberry Pi", "Engineering & Manufacturing", ["raspberry pi"]),
    ("PLC", "Engineering & Manufacturing", ["plc", "programmable logic controller"]),
]

# (display name, aliases)
SOFT_SKILLS = [
    ("Communication", [
        "communication", "communications", "communication skills", "written communication",
        "verbal communication", "effective communication", "communicate", "communicated", "communicating",
    ]),
    ("Leadership", ["leadership", "team leadership", "leading teams", "lead teams", "led a team", "led teams"]),
    ("Teamwork", ["teamwork", "team work", "team player", "team environment", "works well in a team"]),
    ("Problem Solving", [
        "problem solving", "problem-solving", "problem solver", "analytical problem solving",
        "solve problems", "solved problems", "troubleshooting",
    ]),
    ("Time Management", [
        "time management", "manage time", "managing time", "meeting deadlines",
        "meet deadlines", "deadline management",
    ]),
    ("Adaptability", [
        "adaptability", "adaptable", "adapt", "adapted", "adapting", "quick learner", "fast learner",
    ]),
    ("Critical Thinking", ["critical thinking", "critical thinker", "think critically"]),
    ("Creativity", ["creativity", "creative thinking", "innovative thinking"]),
    ("Collaboration", [
        "collaboration", "collaborations", "collaborate", "collaborated", "collaborating",
        "cross-functional teams", "cross functional teams",
    ]),
    ("Attention to Detail", [
        "attention to detail", "detail-oriented", "detail oriented", "detail orientation", "detail focused",
    ]),
    ("Interpersonal Skills", ["interpersonal skills", "interpersonal communication", "relationship building"]),
    ("Presentation Skills", ["presentation skills", "presentations", "presentation", "presenting", "presented"]),
    ("Negotiation", ["negotiation", "negotiations", "negotiating", "negotiate", "negotiation skills"]),
    ("Conflict Resolution", ["conflict resolution", "conflict management", "resolving conflicts", "resolve conflicts"]),
    ("Emotional Intelligence", ["emotional intelligence", "empathy", "self-awareness", "self awareness"]),
    ("Work Ethic", ["work ethic", "strong work ethic", "dedicated", "dedication", "dependable", "reliable"]),
    ("Organizational Skills", [
        "organizational skills", "organisation skills", "organization skills", "organizational ability",
        "multitasking", "prioritization", "task prioritization",
    ]),
    ("Analytical Thinking", ["analytical thinking", "analytical skills", "analytical mindset", "analysis skills"]),
    ("Decision Making", ["decision making", "decision-making", "make decisions", "sound judgment"]),
    ("Customer Service", ["customer service", "customer support", "client relations", "customer satisfaction"]),
    ("Mentoring", ["mentoring", "mentorship", "mentor", "mentored", "coaching", "coached"]),
    ("Active Listening", ["active listening", "listening skills"]),
    ("Public Speaking", ["public speaking", "public presentations"]),
    ("Stress Management", [
        "stress management", "work under pressure", "working under pressure", "works well under pressure",
    ]),
    ("Self-Motivation", [
        "self-motivated", "self motivated", "self-starter", "self starter", "initiative", "proactive",
    ]),
]


def _build_catalog() -> tuple[list[dict], dict[str, dict]]:
    catalog: list[dict] = []
    for name, category, aliases in TECHNICAL_SKILLS:
        catalog.append({"name": name, "kind": "technical", "category": category, "aliases": aliases})
    for name, aliases in SOFT_SKILLS:
        catalog.append({"name": name, "kind": "soft", "category": "Soft Skills", "aliases": aliases})
    return catalog, {item["name"]: item for item in catalog}


SKILL_CATALOG, SKILL_BY_NAME = _build_catalog()


def _alias_pattern(alias: str) -> str:
    """Build a case-insensitive pattern for one alias with safe boundaries."""
    escaped = re.escape(alias.strip().lower())
    # Spaces inside a multi-word alias may appear as spaces or hyphens.
    escaped = re.sub(r"\\\s+", r"[\\s\\-]+", escaped)
    return rf"(?<![a-z0-9]){escaped}(?![a-z0-9+#])"


@lru_cache(maxsize=1)
def _compiled_patterns() -> list[tuple[str, re.Pattern, dict]]:
    entries: list[tuple[str, str, dict]] = []
    for skill in SKILL_CATALOG:
        for alias in skill["aliases"]:
            entries.append((alias.lower(), alias, skill))
    # Longest aliases first so shorter aliases inside them are ignored.
    entries.sort(key=lambda item: (-len(item[0]), item[0]))
    return [(key, re.compile(_alias_pattern(alias)), skill) for key, alias, skill in entries]


def extract_skills(text: str) -> dict:
    """Extract recognized technical and soft skills from text."""
    if not text:
        return _empty_skill_result()

    lowered = text.lower().replace("\u2019", "'").replace("\u2018", "'")
    occupied: list[tuple[int, int]] = []
    found: dict[str, dict] = {}
    first_position: dict[str, int] = {}

    for _, pattern, skill in _compiled_patterns():
        for match in pattern.finditer(lowered):
            start, end = match.span()
            if start == end:
                continue
            if any(start < used_end and end > used_start for used_start, used_end in occupied):
                continue
            occupied.append((start, end))
            name = skill["name"]
            if name not in found:
                found[name] = {"name": name, "kind": skill["kind"], "category": skill["category"]}
                first_position[name] = start

    ordered = sorted(found.values(), key=lambda item: first_position[item["name"]])
    technical = [{"name": item["name"], "category": item["category"]} for item in ordered if item["kind"] == "technical"]
    soft = [{"name": item["name"]} for item in ordered if item["kind"] == "soft"]

    by_category: dict[str, list[str]] = {}
    for item in technical:
        by_category.setdefault(item["category"], []).append(item["name"])

    return {
        "technical": technical,
        "soft": soft,
        "technical_count": len(technical),
        "soft_count": len(soft),
        "total_count": len(technical) + len(soft),
        "by_category": by_category,
    }


def _empty_skill_result() -> dict:
    return {
        "technical": [],
        "soft": [],
        "technical_count": 0,
        "soft_count": 0,
        "total_count": 0,
        "by_category": {},
    }


def all_skill_dicts(skills: dict) -> list[dict]:
    """Return technical and soft skills as one list of dictionaries."""
    result = []
    for item in skills.get("technical", []):
        result.append({"name": item["name"], "kind": "technical", "category": item.get("category", "Technical")})
    for item in skills.get("soft", []):
        result.append({"name": item["name"], "kind": "soft", "category": "Soft Skills"})
    return result
