# Architecture Design

This document explains the architecture and design decisions of PR Review Agent.

## Agent Loop Pattern

The agent implements a **Plan/Act/Reflect** loop, a common pattern in AI agent systems:

```
┌─────────────────────────────────────────────────────────┐
│                      Agent Loop                          │
│                                                          │
│    ┌──────────┐    ┌──────────┐    ┌──────────┐        │
│    │   PLAN   │───▶│   ACT    │───▶│ REFLECT  │        │
│    └──────────┘    └──────────┘    └──────────┘        │
│         ▲                               │               │
│         │                               │               │
│         └───────────────────────────────┘               │
│                  (if not done)                          │
└─────────────────────────────────────────────────────────┘
```

### Plan Phase
- Analyzes the input (base ref, head ref, mode)
- Creates a sequential plan of actions:
  1. Collect diff from git
  2. Parse statistics
  3. Analyze risks
  4. Generate review content
  5. Validate report

### Act Phase
- Executes each planned action using available tools
- Tools are specialized modules:
  - `git_tools.py`: Git operations (diff, file list)
  - `rules.py`: Heuristic analysis
  - `llm.py`: Content generation

### Reflect Phase
- Validates the generated report
- Checks for required sections
- Could trigger re-generation (not implemented yet)
- Marks task as done or failed

## Module Architecture

```
┌─────────────────────────────────────────────────────────┐
│                        CLI                               │
│                      (cli.py)                            │
└─────────────────────────┬───────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────────┐
│                    Agent Core                            │
│                     (core.py)                            │
│  ┌─────────────────────────────────────────────────┐   │
│  │              ReviewAgent                         │   │
│  │  - config: AgentConfig                          │   │
│  │  - state: AgentState                            │   │
│  │  - run() → plan/act/reflect loop                │   │
│  └─────────────────────────────────────────────────┘   │
└───────────┬─────────────┬─────────────┬─────────────────┘
            │             │             │
            ▼             ▼             ▼
      ┌──────────┐  ┌──────────┐  ┌──────────┐
      │git_tools │  │  rules   │  │   llm    │
      └──────────┘  └──────────┘  └──────────┘
            │             │             │
            └─────────────┴─────────────┘
                          │
                          ▼
                   ┌──────────┐
                   │  render  │
                   └──────────┘
                          │
                          ▼
                   ┌──────────┐
                   │  Output  │
                   │ (MD/JSON)│
                   └──────────┘
```

## Data Flow

1. **Input**: CLI arguments → `AgentConfig`
2. **Git Data**: `git_tools.py` → diff content, file list
3. **Statistics**: `git_tools.py` → `DiffStats`
4. **Risk Analysis**: `rules.py` → `RiskAnalysis`
5. **Content Generation**: `llm.py` → summary, bullets, notes
6. **Report Assembly**: `core.py` → `ReviewReport`
7. **Output**: `render.py` → Markdown + JSON files

## LLM Strategy

The agent supports multiple LLM backends with graceful fallback:

```
┌─────────────────────────────────────────┐
│              get_llm(mode)              │
└───────────────────┬─────────────────────┘
                    │
        ┌───────────┼───────────┐
        ▼           ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐
   │  Demo   │ │ OpenAI  │ │Anthropic│
   │   LLM   │ │   LLM   │ │   LLM   │
   └─────────┘ └────┬────┘ └────┬────┘
        ▲           │           │
        │           │           │
        └───────────┴───────────┘
            (fallback if no API key)
```

### DemoLLM
- Template-based generation using heuristics
- No external API calls
- Always available as fallback

### API LLMs
- OpenAI: Uses gpt-4o-mini
- Anthropic: Uses claude-3-5-sonnet
- Falls back to DemoLLM if key missing

## Risk Analysis

Heuristic checks run in `rules.py`:

| Check | Description | Severity |
|-------|-------------|----------|
| Secret Detection | Scans for API keys, passwords, tokens | 9 |
| Risky Files | Auth, payment, migrations, infra | 6 |
| Large Diff | >500 lines changed | 3-5 |
| Missing Tests | Source changed, no test files | 4 |
| Code Deletion | Significant removal | 3 |
| Config Changes | JSON, YAML, TOML files | 3 |

Risk score is calculated from the sum of triggered check severities, normalized to 0-100.

## Pydantic Schemas

All data structures are defined as Pydantic models in `schemas.py`:

- `DiffStats`: File and line change counts
- `RiskAnalysis`: Score, risks, hotspots, test suggestions
- `MergeReadiness`: Ready boolean, reason, blockers
- `ReviewReport`: Complete report with all sections
- `AgentState`: Internal state for the agent loop

Benefits:
- Type safety and validation
- Easy JSON serialization
- Clear data contracts between modules

## Testing Strategy

Tests are organized by module:

- `test_rules.py`: Heuristic rule testing
  - Secret detection patterns
  - Risky file identification
  - Risk score calculation

- `test_schema.py`: Schema validation
  - Field validation
  - Serialization
  - Default values

## Future Improvements

1. **Chunked Analysis**: Split large diffs for better analysis
2. **Language Rules**: Language-specific patterns (Python, JS)
3. **GitHub Integration**: Post comments directly to PRs
4. **Caching**: Cache LLM responses for similar diffs
5. **Custom Rules**: User-defined rules via YAML config
