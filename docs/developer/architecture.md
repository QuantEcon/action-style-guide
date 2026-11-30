---
title: Architecture
---

# Architecture

Technical documentation for developers working on the QuantEcon Style Guide Checker.

## System Overview

```
┌─────────────────────────────────────────────────────┐
│                GitHub Actions Workflow                │
│  (Triggered by issue comment or schedule)            │
└──────────────────────────┬──────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────┐
│                      action.yml                      │
│  Installs uv, syncs deps, invokes action.py via uv   │
└──────────────────────────┬──────────────────────────┘
                           │
              ┌────────────┴────────────┐
              ▼                         ▼
┌──────────────────────┐   ┌──────────────────────────┐
│   github_handler.py   │   │       reviewer.py         │
│ GitHub API, PR ops    │   │ LLM coordination,         │
│ Comment parsing       │   │ Sequential rule processing │
│ Branch/commit         │   │ Response parsing           │
└──────────────────────┘   └────────────┬─────────────┘
                                        │
                    ┌───────────────────┼──────────────┐
                    ▼                   ▼              ▼
          ┌──────────────┐   ┌──────────────┐  ┌─────────────┐
          │ prompts/      │   │ fix_applier   │  │Anthropic API│
          │ prompt.md     │   │Apply fixes    │  │(Claude)     │
          │  + rules/*.md │   │Validate       │  └─────────────┘
          └──────────────┘   └──────────────┘
```

`categories.py` is the single source of truth for the 8 category names
(`writing`, `math`, `code`, `jax`, `figures`, `references`, `links`,
`admonitions`); every other module imports `VALID_CATEGORIES` from it.

## Two Entry Points, One Engine

- **`action.py`**: GitHub Action entry point. Reads files via GitHub API, creates PRs with fixes.
- **`cli.py`** (`qestyle` command): Local CLI for authors. Reads files from disk, writes report to file.
- Both use the **same `StyleReviewer`**, prompts, rules, and `fix_applier` — results are identical.

## Core Components

### Entry Point (`action.py`)

The main orchestrator:
- Parses CLI arguments from GitHub Actions
- Initializes `GitHubHandler` and `StyleReviewer`
- Routes to single lecture or bulk review modes
- Manages GitHub outputs for workflow integration

### GitHub Handler (`github_handler.py`)

Manages all GitHub API interactions using PyGithub:

- Parse trigger comments (`@qe-style-checker lecture_name [categories]`)
- Find and read lecture files from repository
- Create branches, commit fixes
- Create pull requests with formatted descriptions
- Add detailed comments to PRs (applied fixes, style suggestions)

### Style Reviewer (`reviewer.py`)

The LLM coordination layer. Key architectural decisions:

1. **Single-Rule Processing**: Each rule checked individually via separate LLM calls. Guarantees comprehensive coverage — LLM doesn't skip rules. Fixes applied after each rule, so subsequent rules see updated content.

2. **Sequential Category Processing**: Categories processed one at a time (Writing → Math → Code → JAX → Figures → References → Links → Admonitions). Each category's fixes applied before next category starts.

3. **Rule Type Separation**:
   - `rule`: Mechanical fixes, automatically applied
   - `style`: Subjective suggestions, collected for human review
   - `migrate`: Legacy pattern updates, treated as suggestions

Key classes:
- `AnthropicProvider` — Claude API wrapper with adaptive thinking; always streams; a refusal raises `ModelRefusalError`
- `StyleReviewer` — Main review orchestrator

### Prompt Construction (`reviewer.create_single_rule_prompt`)

For each rule, the reviewer builds an LLM prompt as:

```
[Shared base prompt (prompts/prompt.md)]
  + [Single rule definition from rules/{category}-rules.md]
  + [Lecture content]
  → LLM
```

The base prompt is rule-agnostic — a single `prompts/prompt.md` file is
shared across all 8 categories. Scope and analysis context come from the
rule definitions themselves, which prevents signal dilution from
category-specific instructions.

### Fix Applier (`fix_applier.py`)

Programmatically applies fixes to content:

- ~50% reduction in output tokens (LLM doesn't generate full corrected content)
- More reliable than LLM-generated corrections
- Validates fix quality before applying (identical text detection, missing fields)

## Data Flow — Single Lecture Review

```
1. Trigger: @qe-style-checker aiyagari writing,math
                    │
2. Parse Comment    ▼
   lecture = "aiyagari", categories = ["writing", "math"]
                    │
3. Load Content     ▼
   content = github_handler.get_lecture_content("lectures/aiyagari.md")
                    │
4. For each category:
   │  For each rule in category (in priority order):
   │     i.   Create focused prompt (prompt + single rule + content)
   │     ii.  Send to Claude API (adaptive thinking)
   │     iii. Parse response for violations
   │     iv.  If rule.type == 'rule': apply_fixes(content, violations)
   │     v.   Update content for next rule
   │
5. Create PR         ▼
   - Branch: style-guide/aiyagari-20251208-143022
   - Commit corrected content
   - PR with summary + comments
```

## Rule Processing Order

Rules are processed in a defined order within each category. The principle: **mechanical → structural → stylistic → creative**.

```python
RULE_EVALUATION_ORDER = {
    'writing': [
        'qe-writing-008',  # Whitespace formatting (mechanical)
        'qe-writing-001',  # Paragraph structure (structural)
        'qe-writing-004',  # Capitalization (mechanical)
        'qe-writing-006',  # Title capitalization (mechanical)
        'qe-writing-005',  # Bold/italic formatting (mechanical)
        'qe-writing-002',  # Clarity and conciseness (stylistic)
        'qe-writing-003',  # Logical flow (creative)
        'qe-writing-007',  # Visual elements (creative)
    ],
}
```

This ensures simple fixes don't get confused by complex content, later rules see cleaner content, and subjective rules are evaluated last.

## LLM Integration

### Model Configuration

| Setting | Value |
|---------|-------|
| Provider | Anthropic |
| Model | Claude Sonnet 5.5 (`claude-sonnet-5-5`); any current model via `llm-model` |
| Thinking | Adaptive, effort `high` (no fixed budget) |
| Temperature | Not sent (current models reject custom sampling) |
| Max Tokens | 64,000 output tokens |
| Streaming | Always (required at this `max_tokens`) |
| Failure handling | A refused or failed rule is a warning; a run where every rule fails raises |

### Extended Thinking

Without extended thinking, the model commits tokens before finishing analysis — it reports a violation, then realizes the text is compliant, producing ~43% false positive rate. Extended thinking lets the model reason internally before any output, reducing false positives to **0%**.

See [Extended Thinking Results](extended-thinking.md) for experiment data.

### Prompt Structure

```
[Minimal prompt]          ← ~40 lines, rule-agnostic
- Identity: "You are a style checker..."
- Task: "Find violations, verify, report confirmed only"
- Response format template

[Style Guide Rule]        ← One rule at a time
- Rule definition with scope, criteria, examples

[Lecture Content]          ← Full lecture markdown
```

### Response Format

LLM responses use structured markdown:

````markdown
# Review Results

## Summary
[Brief finding summary]

## Issues Found
[NUMBER]

## Violations

### Violation 1: qe-writing-001 - Rule Title
**Severity:** error
**Location:** Line X / Section "Name"
**Description:** [Why this violates the rule]
**Current text:**
~~~markdown
[Exact problematic text]
~~~
**Suggested fix:**
~~~markdown
[Corrected text]
~~~
**Explanation:** [Reasoning]
````

## Cost Estimation

| Scope | Estimated Cost |
|-------|---------------|
| Single category | $0.01–0.05 |
| All 8 categories | $0.08–0.40 |

Depends on lecture length and violations found.

## Repository Structure

```
action-style-guide/
├── action.yml                 # GitHub Action definition
├── pyproject.toml             # Package + dep manifest (uv-managed)
├── uv.lock                    # Reproducible dep lockfile
├── style_checker/             # Main package
│   ├── __init__.py            # Version (__version__)
│   ├── categories.py          # Single source of truth for VALID_CATEGORIES
│   ├── cli.py                 # Local CLI entry point (qestyle)
│   ├── action.py              # GitHub Action entry point
│   ├── reviewer.py            # LLM review engine (shared)
│   ├── fix_applier.py         # Apply fixes to files (shared)
│   ├── github_handler.py      # GitHub API (action only)
│   ├── prompts/               # Single shared prompt.md (+ v0.6.1 archive)
│   └── rules/                 # Per-category rule definitions
├── tests/                     # Test suite
├── docs/                      # Documentation (this site)
└── examples/                  # Example workflows
```
