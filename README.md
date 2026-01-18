# PR Review Agent

An AI-powered code review agent that analyzes git diffs and generates structured review reports. Built with a **plan/act/reflect** agent loop architecture.

## What is this?

PR Review Agent automatically reviews code changes and produces:
- **Markdown report** with executive summary, risk analysis, and merge recommendations
- **JSON report** for programmatic consumption
- **Risk scoring** based on heuristic analysis of the changes

It runs in **demo mode by default** (no API keys required), making it easy to try out and demonstrate.

## What is an AI Agent?

This project implements an **agent loop** pattern:

1. **Plan**: The agent analyzes the task and creates a step-by-step plan
2. **Act**: Executes each step using available tools (git diff, heuristic analysis, LLM generation)
3. **Reflect**: Validates the results and decides if the task is complete or needs adjustment

This architecture allows the agent to handle complex tasks autonomously while maintaining transparency about its decision-making process.

## Quick Start

```bash
# Clone the repository
git clone https://github.com/Pera213-max/pr-review-agent.git
cd pr-review-agent

# Install dependencies
pip install -e .

# Run in demo mode (no API keys needed)
python -m pr_review_agent run --base origin/main --head HEAD --mode demo
```

## Example Output

```
Review completed successfully!
  Markdown: output/review_20250118_120000.md
  JSON:     output/review_20250118_120000.json

Risk Score: 25/100
Merge Ready: Yes
```

The generated report includes:
- **Summary**: Executive overview of the changes
- **Change Overview**: Files modified, lines added/removed
- **Potential Risks**: Security concerns, risky file changes, missing tests
- **Suggested Tests**: Recommendations for test coverage
- **Merge Readiness**: Yes/No with reasoning

See [docs/EXAMPLE_OUTPUT.md](docs/EXAMPLE_OUTPUT.md) for a complete sample report.

## Modes

### Demo Mode (Default)
```bash
python -m pr_review_agent run --mode demo
```
Uses template-based generation with heuristic analysis. No API keys required.

### OpenAI Mode
```bash
export OPENAI_API_KEY=sk-...
python -m pr_review_agent run --mode openai
```
Uses GPT-4 for enhanced review generation.

### Anthropic Mode
```bash
export ANTHROPIC_API_KEY=sk-ant-...
python -m pr_review_agent run --mode anthropic
```
Uses Claude for enhanced review generation.

## CLI Reference

```bash
python -m pr_review_agent run [OPTIONS]

Options:
  --base TEXT          Base ref for comparison (default: origin/main)
  --head TEXT          Head ref to review (default: HEAD)
  --mode [demo|openai|anthropic]  LLM mode (default: demo)
  --diff-file PATH     Use a diff file instead of git
  --out-dir PATH       Output directory (default: output/)
  --max-diff-lines INT Max lines before truncation (default: 2000)
  -v, --verbose        Enable verbose logging
```

## Project Structure

```
pr-review-agent/
  pr_review_agent/
    __init__.py
    __main__.py      # Entry point for python -m
    cli.py           # Command-line interface
    core.py          # Plan/act/reflect agent loop
    git_tools.py     # Git diff and file operations
    rules.py         # Heuristic risk analysis
    llm.py           # LLM interface (Demo, OpenAI, Anthropic)
    render.py        # Report generation (MD, JSON)
    schemas.py       # Pydantic data models
    utils.py         # Logging and helpers
  tests/
    test_rules.py    # Risk analysis tests
    test_schema.py   # Schema validation tests
  docs/
    DESIGN.md        # Architecture documentation
    EXAMPLE_OUTPUT.md
```

## Security

- No secrets are committed to this repository
- API keys are loaded from environment variables only
- The `.env` file is gitignored
- Copy `.env.example` to `.env` and add your keys

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run linter
ruff check .

# Format code
ruff format .
```

## Roadmap

Future enhancements planned:
- [ ] GitHub PR comment integration via GitHub Actions
- [ ] Chunked analysis for very large diffs
- [ ] Language-specific rules (Python, JavaScript, etc.)
- [ ] Custom rule configuration via YAML
- [ ] Caching for faster re-runs

## License

MIT License - see [LICENSE](LICENSE) for details.
