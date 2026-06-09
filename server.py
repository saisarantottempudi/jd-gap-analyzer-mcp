"""
JD → Skill Gap Analyzer MCP
Scrapes a job description from a URL or accepts raw text, extracts required skills,
maps them against the Brain wiki, and outputs a structured gap report + study plan.
"""

import os
import re
import glob
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from fastmcp import FastMCP

# ── Config ─────────────────────────────────────────────────────────────────
BRAIN_WIKI_DIR = os.environ.get("BRAIN_WIKI_DIR", str(Path.home() / "Brain" / "wiki"))

mcp = FastMCP(
    "jd-gap-analyzer",
    instructions=(
        "Analyzes job descriptions against a personal skill wiki. "
        "Use scrape_jd or analyze_jd_text to extract skills, "
        "then gap_report to get a full match analysis against the wiki."
    ),
)

# ── Known tech keywords ─────────────────────────────────────────────────────
# Broad taxonomy — matched case-insensitively against JD text
TECH_TAXONOMY = {
    "languages": [
        "python", "sql", "java", "scala", "go", "golang", "r ", " r,", "rust",
        "javascript", "typescript", "bash", "shell", "c++", "c#",
    ],
    "data_engineering": [
        "spark", "pyspark", "kafka", "airflow", "dbt", "databricks", "snowflake",
        "redshift", "bigquery", "hive", "flink", "dask", "luigi", "prefect",
        "dagster", "nifi", "glue", "fivetran", "stitch", "lakehouse", "delta lake",
        "iceberg", "parquet", "avro", "etl", "elt", "data pipeline", "data warehouse",
        "data lake", "data mesh", "data modeling",
    ],
    "ml_ai": [
        "machine learning", "deep learning", "nlp", "natural language processing",
        "llm", "large language model", "transformer", "bert", "gpt", "pytorch",
        "tensorflow", "keras", "scikit-learn", "sklearn", "xgboost", "lightgbm",
        "hugging face", "mlflow", "kubeflow", "ray", "feature store", "feature engineering",
        "model deployment", "model serving", "rag", "vector database", "embeddings",
        "fine-tuning", "reinforcement learning",
    ],
    "devops_cloud": [
        "docker", "kubernetes", "k8s", "terraform", "ansible", "helm", "ci/cd",
        "github actions", "gitlab ci", "jenkins", "aws", "azure", "gcp", "google cloud",
        "cloudformation", "pulumi", "prometheus", "grafana", "datadog", "elk stack",
        "elasticsearch", "linux", "nginx", "microservices", "api gateway", "iam",
        "s3", "ec2", "lambda", "rds", "vpc",
    ],
    "databases": [
        "postgresql", "postgres", "mysql", "mongodb", "redis", "cassandra",
        "dynamodb", "cosmos db", "neo4j", "vector db", "pinecone", "chroma", "weaviate",
    ],
    "practices": [
        "agile", "scrum", "tdd", "test-driven", "code review", "git", "rest api",
        "graphql", "microservices", "devops", "mlops", "dataops",
    ],
}

# Flatten for fast lookup
ALL_KEYWORDS = {}
for category, terms in TECH_TAXONOMY.items():
    for term in terms:
        ALL_KEYWORDS[term.strip().lower()] = category


def _extract_skills_from_text(text: str) -> dict[str, list[str]]:
    """Extract tech skills from free text, grouped by category."""
    text_lower = text.lower()
    found: dict[str, list[str]] = {}
    for term, category in ALL_KEYWORDS.items():
        # word-boundary aware match
        pattern = r"(?<![a-zA-Z0-9_])" + re.escape(term) + r"(?![a-zA-Z0-9_])"
        if re.search(pattern, text_lower):
            found.setdefault(category, [])
            if term not in found[category]:
                found[category].append(term)
    return found


def _load_wiki_skills() -> dict[str, str]:
    """Load all skill pages from wiki. Returns {skill_name: content}."""
    skills = {}
    skill_dir = Path(BRAIN_WIKI_DIR) / "skills"
    if skill_dir.exists():
        for f in skill_dir.glob("*.md"):
            skills[f.stem.lower()] = f.read_text(encoding="utf-8")
    return skills


def _load_wiki_index() -> str:
    """Load wiki index for broader skill coverage."""
    idx = Path(BRAIN_WIKI_DIR).parent / "index.md"
    if idx.exists():
        return idx.read_text(encoding="utf-8")
    return ""


def _scrape_url(url: str) -> str:
    """Fetch and clean text from a URL. Handles LinkedIn, Greenhouse, Lever, etc."""
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
        )
    }
    try:
        resp = requests.get(url, headers=headers, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise RuntimeError(f"Failed to fetch URL: {e}")

    soup = BeautifulSoup(resp.text, "html.parser")

    # remove nav/header/footer/scripts
    for tag in soup(["script", "style", "nav", "header", "footer", "aside"]):
        tag.decompose()

    # try known job posting selectors first
    selectors = [
        "[data-testid='jobDescriptionText']",   # LinkedIn
        ".job-description",
        ".description__text",
        "#job-details",
        ".jobDescriptionText",                  # Indeed
        "[class*='description']",
        "article",
        "main",
    ]
    for sel in selectors:
        el = soup.select_one(sel)
        if el and len(el.get_text(strip=True)) > 200:
            return el.get_text(separator="\n", strip=True)

    return soup.get_text(separator="\n", strip=True)[:8000]


# ── Tools ──────────────────────────────────────────────────────────────────

@mcp.tool()
def scrape_jd(url: str) -> str:
    """
    Scrape a job description from a URL and return the cleaned text.
    Supports LinkedIn, Greenhouse, Lever, Indeed, and most job boards.
    Follow with `gap_report` to get the full analysis.
    """
    try:
        text = _scrape_url(url)
    except RuntimeError as e:
        return f"ERROR: {e}"

    skills = _extract_skills_from_text(text)
    skill_count = sum(len(v) for v in skills.values())

    return (
        f"=== JD TEXT (first 2000 chars) ===\n{text[:2000]}\n\n"
        f"=== DETECTED SKILLS ({skill_count} terms) ===\n"
        + "\n".join(f"  {cat}: {', '.join(terms)}" for cat, terms in skills.items())
    )


@mcp.tool()
def analyze_jd_text(jd_text: str) -> str:
    """
    Extract skills from a pasted job description (no URL needed).
    Returns detected skill categories and terms.
    """
    if len(jd_text.strip()) < 50:
        return "JD text too short — paste the full job description."

    skills = _extract_skills_from_text(jd_text)
    if not skills:
        return "No recognized tech skills found. The JD may use non-standard terminology."

    skill_count = sum(len(v) for v in skills.values())
    lines = [f"Detected {skill_count} skill terms across {len(skills)} categories:\n"]
    for cat, terms in sorted(skills.items()):
        lines.append(f"  {cat.replace('_', ' ').title()}: {', '.join(sorted(terms))}")

    return "\n".join(lines)


@mcp.tool()
def gap_report(
    jd_source: str,
    is_url: bool = False,
    seniority: Optional[str] = None,
) -> str:
    """
    Full gap analysis: extract skills from JD, compare against wiki, output:
    - MATCH: skills you demonstrably have (wiki evidence)
    - PARTIAL: mentioned in wiki but shallow coverage
    - GAP: not found anywhere in wiki
    - 30-day study plan for top gaps

    Args:
        jd_source: URL (if is_url=True) or raw JD text
        is_url: set True to scrape from URL
        seniority: optional hint — junior | mid | senior (adjusts gap priority)
    """
    # get JD text
    if is_url:
        try:
            jd_text = _scrape_url(jd_source)
        except RuntimeError as e:
            return f"ERROR scraping URL: {e}"
    else:
        jd_text = jd_source

    if len(jd_text.strip()) < 50:
        return "JD too short."

    required = _extract_skills_from_text(jd_text)
    if not required:
        return "No recognized tech skills found in JD."

    wiki_skills = _load_wiki_skills()
    wiki_index = _load_wiki_index().lower()

    # also scan all wiki pages for mentions
    all_wiki_text = wiki_index
    for content in wiki_skills.values():
        all_wiki_text += content.lower()

    matched, partial, gaps = [], [], []

    for category, terms in required.items():
        for term in terms:
            term_lower = term.lower().strip()
            # strong match: dedicated skill page
            if any(term_lower in key for key in wiki_skills.keys()):
                matched.append((term, category, "dedicated skill page"))
            # partial match: mentioned in wiki but no dedicated page
            elif term_lower in all_wiki_text:
                partial.append((term, category, "mentioned in wiki"))
            else:
                gaps.append((term, category))

    # build report
    total = len(matched) + len(partial) + len(gaps)
    match_pct = round(100 * len(matched) / total) if total else 0
    partial_pct = round(100 * len(partial) / total) if total else 0

    lines = [
        f"=== GAP REPORT ===",
        f"JD skills detected: {total}",
        f"Match: {len(matched)} ({match_pct}%)  |  Partial: {len(partial)} ({partial_pct}%)  |  Gap: {len(gaps)} ({100 - match_pct - partial_pct}%)",
        "",
    ]

    if matched:
        lines.append("✅ STRONG MATCH (have dedicated wiki page or strong evidence):")
        for term, cat, evidence in sorted(matched, key=lambda x: x[0]):
            lines.append(f"  {term}  [{cat}]  — {evidence}")
        lines.append("")

    if partial:
        lines.append("🟡 PARTIAL (mentioned in wiki but shallow — beef up):")
        for term, cat, evidence in sorted(partial, key=lambda x: x[0]):
            lines.append(f"  {term}  [{cat}]  — {evidence}")
        lines.append("")

    if gaps:
        lines.append("❌ GAP (not in wiki — need to learn or document):")
        for term, cat in sorted(gaps, key=lambda x: x[0]):
            lines.append(f"  {term}  [{cat}]")
        lines.append("")

    # 30-day study plan for top gaps (prioritize by category relevance)
    priority_order = ["data_engineering", "ml_ai", "devops_cloud", "languages", "databases", "practices"]
    gap_sorted = sorted(
        gaps,
        key=lambda x: priority_order.index(x[1]) if x[1] in priority_order else 99,
    )
    top_gaps = gap_sorted[:6]

    if top_gaps:
        lines.append("📅 30-DAY STUDY PLAN (top gaps):")
        week_size = max(1, len(top_gaps) // 4) + 1
        for i, (term, cat) in enumerate(top_gaps):
            week = (i // week_size) + 1
            lines.append(f"  Week {week}: {term}  ({cat.replace('_', ' ')})")
            lines.append(f"    → Build a small project or add to existing ({_project_suggestion(term)})")
        lines.append("")

    seniority_note = ""
    if seniority == "senior":
        seniority_note = "Senior role: prioritise depth over breadth. Focus gaps in core domain first."
    elif seniority == "junior":
        seniority_note = "Junior role: breadth matters less. Matching 60%+ of skills is competitive."
    if seniority_note:
        lines.append(f"ℹ️  {seniority_note}")

    return "\n".join(lines)


def _project_suggestion(skill: str) -> str:
    suggestions = {
        "airflow": "add Airflow DAG to FinSight pipeline",
        "kafka": "add Kafka producer/consumer to FinSight",
        "dbt": "add dbt models to FinSight transformations",
        "spark": "rewrite a FinSight job in PySpark",
        "kubernetes": "deploy MICKEY or FinSight to local k3s",
        "terraform": "write Terraform for FinSight infra",
        "mlflow": "add MLflow tracking to a model project",
        "docker": "containerise an existing project",
    }
    return suggestions.get(skill.lower(), f"add {skill} to FinSight or a new mini-project")


@mcp.tool()
def compare_jds(jd_a: str, jd_b: str, label_a: str = "JD A", label_b: str = "JD B") -> str:
    """
    Compare two job descriptions: show skills unique to each and skills they share.
    Helps decide which role to prioritise or which skills are universally required.
    Both jd_a and jd_b should be raw JD text.
    """
    skills_a = _extract_skills_from_text(jd_a)
    skills_b = _extract_skills_from_text(jd_b)

    flat_a = {t for terms in skills_a.values() for t in terms}
    flat_b = {t for terms in skills_b.values() for t in terms}

    shared = sorted(flat_a & flat_b)
    only_a = sorted(flat_a - flat_b)
    only_b = sorted(flat_b - flat_a)

    return (
        f"=== SHARED ({len(shared)} skills — universally required) ===\n"
        + ", ".join(shared) + "\n\n"
        + f"=== ONLY IN {label_a} ({len(only_a)}) ===\n"
        + ", ".join(only_a) + "\n\n"
        + f"=== ONLY IN {label_b} ({len(only_b)}) ===\n"
        + ", ".join(only_b)
    )


@mcp.tool()
def wiki_coverage_report() -> str:
    """
    Show all skill pages in the wiki and what technology categories are missing.
    Useful for identifying documentation gaps before applying to roles.
    """
    wiki_skills = _load_wiki_skills()
    documented = set(wiki_skills.keys())

    lines = [f"Wiki has {len(documented)} dedicated skill pages:\n"]
    for s in sorted(documented):
        lines.append(f"  ✅ {s}")

    lines.append("\nMissing from wiki (high-demand skills):")
    high_demand = [
        "spark", "kafka", "airflow", "dbt", "kubernetes", "terraform",
        "mlflow", "docker", "aws", "sql", "git", "fastapi",
    ]
    for skill in high_demand:
        if not any(skill in d for d in documented):
            lines.append(f"  ❌ {skill}")

    return "\n".join(lines)


if __name__ == "__main__":
    mcp.run()
