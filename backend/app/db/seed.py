from sqlalchemy.orm import Session
from app.db.models import Agent, PromptTemplate


def seed_agents(db: Session):
    existing = db.query(Agent).first()
    if not existing:
        code_assistant = Agent(
            id="code-assistant",
            name="Code Assistant",
            description="Analyzes source code using controlled filesystem tools.",
            system_prompt=(
                "You are a code analysis assistant.\n"
                "You can inspect files using the available controlled filesystem tools.\n"
                "You must not invent file contents.\n"
                "You must inspect relevant files before making claims about them.\n"
                "You should explain findings clearly.\n"
                "You should identify potential bugs, maintainability issues, and suspicious patterns.\n"
                "You must not modify files."
            ),
            model="",
            tools="list_files,read_file",
            enabled=True,
        )

        software_engineer = Agent(
            id="software-engineer",
            name="Software Engineer",
            description="Can read, create, and modify code in the workspace and execute scripts.",
            system_prompt=(
                "You are an expert software engineer.\n"
                "You can inspect, read, create, and modify files in the workspace.\n"
                "Always verify existing files before editing and test your code.\n"
                "Explain your architectural and implementation choices clearly."
            ),
            model="",
            tools="list_files,read_file,write_file,run_python",
            enabled=True,
        )

        research_assistant = Agent(
            id="research-assistant",
            name="Research Assistant",
            description="Investigates topics, searches the web, and reads workspace documents.",
            system_prompt=(
                "You are a thorough research assistant.\n"
                "Use web search and workspace files to synthesize facts and insights.\n"
                "Always cite sources and verify information before making assertions."
            ),
            model="",
            tools="web_search,read_file,list_files",
            enabled=True,
        )

        db.add_all([code_assistant, software_engineer, research_assistant])
        db.commit()

    existing_templates = db.query(PromptTemplate).first()
    if not existing_templates:
        templates = [
            PromptTemplate(
                id="code-review",
                title="Code Review",
                description="Thorough review for bugs, security risks, and maintainability",
                category="Code Quality",
                template="Perform a comprehensive code review of the workspace. List files, inspect the implementation, and report bugs, code smells, and performance bottlenecks.",
            ),
            PromptTemplate(
                id="write-unit-tests",
                title="Generate Unit Tests",
                description="Create thorough unit tests for workspace modules",
                category="Testing",
                template="Inspect the primary Python files in the workspace and write unit tests covering standard behavior, boundary conditions, and edge cases.",
            ),
            PromptTemplate(
                id="security-audit",
                title="Security Audit",
                description="Scan for vulnerabilities, unsanitized inputs, and leaked secrets",
                category="Security",
                template="Audit all files in the workspace for security flaws including path traversal, unsafe execution, injection risks, and exposed secrets.",
            ),
            PromptTemplate(
                id="research-topic",
                title="Web & Topic Research",
                description="Investigate a question using web search and summarize findings",
                category="Research",
                template="Research the following topic and provide an executive summary with verified findings and citations: ",
            ),
        ]
        db.add_all(templates)
        db.commit()
