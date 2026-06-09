# jd-gap-analyzer-mcp

An MCP server that turns any job description into a personalized gap report. Scrapes JDs from URLs, extracts required skills via a curated tech taxonomy (150+ terms across data engineering, ML/AI, DevOps, cloud, databases), and maps them against your Brain wiki — producing a structured MATCH / PARTIAL / GAP breakdown with a 30-day study plan.

## Tools

| Tool | What it does |
|------|-------------|
| `scrape_jd` | Scrape + skill-extract from a job URL |
| `analyze_jd_text` | Extract skills from pasted JD text |
| `gap_report` | Full match analysis vs. wiki + study plan |
| `compare_jds` | Side-by-side comparison of two JDs |
| `wiki_coverage_report` | Show documented skills + high-demand gaps |

## Skill taxonomy covers

**150+ terms across:** Python/SQL/Scala/Go, Spark/Kafka/Airflow/dbt/Databricks/Snowflake, PyTorch/TensorFlow/HuggingFace/MLflow/RAG, Docker/Kubernetes/Terraform/AWS/GCP/Azure, PostgreSQL/MongoDB/Redis/Pinecone, and more.

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Claude Code Integration

Add to `~/.claude/settings.json`:

```json
{
  "mcpServers": {
    "jd-gap-analyzer": {
      "command": "/Users/yourname/projects/jd-gap-analyzer-mcp/venv/bin/python",
      "args": ["/Users/yourname/projects/jd-gap-analyzer-mcp/server.py"],
      "env": {
        "BRAIN_WIKI_DIR": "/Users/yourname/Brain/wiki"
      }
    }
  }
}
```

## Example Queries

- *"Analyze this JD and tell me my skill gaps: [paste JD]"*
- *"Scrape this LinkedIn job and give me a gap report: https://linkedin.com/jobs/..."*
- *"Compare these two JDs and tell me which skills I need for both"*
- *"What skills are missing from my wiki that show up constantly in data engineer JDs?"*

## Stack

- **FastMCP** — MCP server framework
- **requests + BeautifulSoup** — job board scraping
- **stdlib** — regex taxonomy matching, no ML needed
