# QuantEcon Style Guide Checker

[![Version](https://img.shields.io/badge/version-0.7.0-blue.svg)](https://github.com/QuantEcon/action-style-guide/releases)
[![Status](https://img.shields.io/badge/status-active-green.svg)](https://github.com/QuantEcon/action-style-guide)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

> 🚀 **Version 0.7.0**: Extended thinking for zero false positives, minimal unified prompts, local CLI (`qestyle`)

A GitHub Action and local CLI for automated style guide compliance checking of QuantEcon lecture materials using AI-powered analysis.

## Overview

This action automatically reviews MyST Markdown lecture files against the [QuantEcon Style Guide](https://manual.quantecon.org), ensuring consistency across all lecture series. It uses Claude Sonnet 4.5 with extended thinking to check 49 style rules covering writing, mathematics, code, JAX patterns, figures, and more.

## Features

- 🤖 **AI-Powered Review**: Uses Claude Sonnet 4.5 with extended thinking — zero false positives
- 🏷️ **Category-Based Reviews**: Target specific areas (writing, math, code, jax, figures, references, links, admonitions)
- 📝 **Minimal Prompts**: Rule-agnostic prompt + detailed rules = better quality, lower cost
- 🎯 **Flexible Targeting**: Check all categories or focus on specific ones
- 🖥️ **Local CLI**: `qestyle` command runs the same engine locally
- 📅 **Scheduled Reviews**: Weekly automated reviews or on-demand via comments
- 🔄 **Automated Fixes**: Applies fixes programmatically for reliable results
- 🏷️ **PR Management**: Creates labeled PRs with detailed explanations

## Quick Start

### Trigger a Review

Comment on any issue in your lecture repository:

```
@qe-style-checker lecture_name
```

With specific categories:

```
@qe-style-checker lecture_name writing,math
```

**Available Categories:**
- `writing` - Writing style and formatting
- `math` - Mathematics notation and LaTeX
- `code` - Python code style
- `jax` - JAX-specific patterns
- `figures` - Figure formatting and captions
- `references` - Citations and bibliography
- `links` - Hyperlinks and cross-references  
- `admonitions` - Note/warning/tip blocks

If no categories specified, checks all categories sequentially (one at a time, feeding updated content between categories).

## Installation

### 1. Add Workflow to Your Lecture Repository

### 1. Create Workflow File

Create `.github/workflows/style-guide-comment.yml`:

```yaml
name: Style Guide Comment Trigger
on:
  issues:
    types: [opened, edited]
  issue_comment:
    types: [created]

jobs:
  check-trigger:
    if: contains(github.event.comment.body, '@qe-style-checker')
    runs-on: ubuntu-latest
    steps:
      - uses: QuantEcon/action-style-guide@v0.5
        with:
          mode: 'single'
          lectures-path: 'lectures/'
          anthropic-api-key: ${{ secrets.ANTHROPIC_API_KEY }}
          github-token: ${{ secrets.GITHUB_TOKEN }}
          comment-body: ${{ github.event.comment.body || github.event.issue.body }}
```

### 2. Configure Secrets

Add to your repository settings → Secrets and variables → Actions:

- `ANTHROPIC_API_KEY`: Your Anthropic API key for Claude Sonnet 4.5
- `GITHUB_TOKEN`: Automatically provided (or use PAT for extended permissions)

### 3. Configure Labels

Ensure these labels exist in your repository:
- `automated`
- `style-guide`
- `review`

## Configuration Options

| Input | Description | Required | Default |
|-------|-------------|----------|---------|
| `mode` | Review mode: `single` or `bulk` | Yes | - |
| `lectures-path` | Path to lectures directory | No | `lectures/` |
| `anthropic-api-key` | Anthropic API key for Claude Sonnet 4.5 | Yes | - |
| `github-token` | GitHub token for PR creation | Yes | - |
| `comment-body` | Issue comment body (for single mode) | No | - |
| `llm-model` | Specific Claude model to use | No | `claude-sonnet-4-5-20250929` |
| `rule-categories` | Comma-separated categories to check | No | All categories |
| `create-pr` | Whether to create PR with fixes | No | `true` |

### LLM Model

The action uses **Claude Sonnet 5.5** (`claude-sonnet-5-5`) with **adaptive thinking** by default; set `llm-model` to use another current model, such as `claude-opus-5-5`:
- Thinking lets the model reason internally before responding, which sharply reduced false positives in the v0.7.0 experiments
- The model decides how much to think, at effort `high`; no `temperature` or thinking budget is sent, because current models reject them
- Minimal rule-agnostic prompt (~40 lines) + detailed rules (120-235 lines) per category
- See [docs/testing-extended-thinking.md](docs/testing-extended-thinking.md) for experiment results

## Rule Types

The style guide uses a three-tier type system:

### Type: `rule` (Actionable) ✅
Rules that are clearly actionable and will be automatically applied by the action:
- **Writing**: One sentence per paragraph, capitalization, bold/italic usage
- **Mathematics**: Transpose notation (`\top`), matrix brackets, sequence notation
- **Code**: Unicode Greek letters, package installation placement
- **Figures**: Caption formatting, figure naming, axis labels, line width
- **References**: Citation style (`{cite}` vs `{cite:t}`), cross-references
- **Links**: Internal vs cross-series linking syntax
- **Admonitions**: Exercise/solution syntax, nested directive tick counts

### Type: `style` (Advisory) 💡
Subjective guidelines that require human judgment:
- Writing clarity and conciseness
- Logical flow between sections
- Visual element opportunities
- Figure size decisions

### Type: `migrate` (Code Modernization) 🔄
Legacy patterns that should be updated (JAX and code categories only):
- `tic/toc` → `quantecon.Timer()` context manager
- `%timeit` → `quantecon.timeit()` function
- NumPy in-place operations → JAX functional updates
- Implicit random state → explicit JAX PRNG key management

**`rule` types are automatically applied. `style` and `migrate` types are reported as suggestions.**

## Architecture

The action uses a **minimal prompt + extended thinking** architecture with **sequential category processing**:

1. **Prompt** (`style_checker/prompts/*.md`): A single minimal ~40-line prompt (identity + task + format)
2. **Rules** (`style_checker/rules/*.md`): Detailed specifications (~120-235 lines each) with examples
3. **Extended Thinking**: Claude reasons internally (10K token budget) before outputting, eliminating false positives
4. **Categories**: 8 focused areas (writing, math, code, jax, figures, references, links, admonitions)
5. **Sequential Processing**: Processes categories one at a time, feeding the updated document from each category into the next

The prompt is rule-agnostic — scope and analysis context come from the rule definitions themselves.

### How Sequential Processing Works

The action processes categories in order, ensuring all fixes are applied without conflicts:

1. **Category 1 (e.g., Writing)**: Reviews original document → finds violations → applies fixes → **updated document**
2. **Category 2 (e.g., Math)**: Reviews **updated document** → finds violations → applies fixes → **updated document**
3. **Category 3 (e.g., Code)**: Reviews **updated document** → finds violations → applies fixes → **updated document**
4. Continue for all 8 categories...

This approach ensures:
- ✅ All fixes are applied without conflicts
- ✅ Later categories see changes made by earlier categories
- ✅ More coherent and complete final output
- ✅ No skipped fixes due to overlapping changes

**Trade-off**: Sequential processing is slower than parallel (8 sequential API calls vs 8 parallel), but produces more reliable results.

## Example Review Output

When a lecture is reviewed, the action will:

1. **Analyze the file** against all applicable categories
2. **Generate specific suggestions** with detailed explanations
3. **Create a PR** with changes organized by category
4. **Include detailed commit messages** explaining each fix

Example PR description:

```markdown
## Style Guide Review: aiyagari.md

This PR addresses style guide compliance issues found in the Aiyagari model lecture.

### Changes Summary

#### Writing
- Split multi-sentence paragraphs
- Fixed capitalization in section headings

#### Mathematics
- Changed A' to A⊤ for transpose notation
- Converted matrices to square brackets

#### Code
- Added Unicode Greek letters
- Replaced manual timing with qe.Timer()

See commits for detailed explanations of each change.
```

## Local CLI: `qestyle`

The `qestyle` command lets you run the **exact same** review engine locally — same prompts, rules, and fix logic as the GitHub Action.

### Installation

Install directly from GitHub (no PyPI registration needed):

```bash
# Latest release
pip install git+https://github.com/QuantEcon/action-style-guide.git

# Specific version
pip install git+https://github.com/QuantEcon/action-style-guide.git@v0.6

# Development (editable install from local clone)
git clone https://github.com/QuantEcon/action-style-guide.git
cd action-style-guide
pip install -e .
```

Set your Anthropic API key:

```bash
export ANTHROPIC_API_KEY='your-key-here'
```

### Usage

```bash
# Review all categories — applies fixes, writes report to qestyle(all)-lecture.md
qestyle lecture.md

# Check specific categories only
qestyle lecture.md --categories writing
qestyle lecture.md --categories math,code

# Report only, don't modify the file
qestyle lecture.md --dry-run

# Write report to a custom path
qestyle lecture.md -o custom-report.md

# Use a specific model (default: claude-sonnet-5-5)
qestyle lecture.md --model claude-opus-5-5
```

### Output

By default, `qestyle` **applies rule-type fixes** directly to the lecture file and writes a Markdown report to `qestyle({category})-{lecture}.md` alongside the original file. Since lectures live in Git repos, you can review changes with `git diff` and restore with `git checkout`.

If the lecture file has **uncommitted changes**, `qestyle` will warn you and ask to confirm before proceeding — giving you a chance to commit or stash first.

The report contains:
- **Style suggestions** — advisory items requiring human judgment (listed first)
- **Applied fixes** — record of what was automatically changed (at the end)
- **Warnings** — any processing issues

**Dry-run mode** (`--dry-run`): Skips applying fixes — just writes the report. Useful to preview what would change.

### Categories

| Category | Focus |
|----------|-------|
| `writing` | Writing style and formatting |
| `math` | Mathematics notation and LaTeX |
| `code` | Python code style |
| `jax` | JAX-specific patterns |
| `figures` | Figure formatting and captions |
| `references` | Citations and bibliography |
| `links` | Hyperlinks and cross-references |
| `admonitions` | Note/warning/tip blocks |

## Development

### Testing

#### Unit Tests

Run the test suite locally:

```bash
# Install dependencies
pip install -r requirements.txt

# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_github_handler.py -v
```

See [docs/testing-quick-reference.md](docs/testing-quick-reference.md) for more testing options.

#### GitHub Integration Testing

**Test Repository**: [test-action-style-guide](https://github.com/QuantEcon/test-action-style-guide)
- Dedicated test repository with intentional violations
- Safe environment for testing new features
- Automated regression tests

**Real-World Testing**: [lecture-python-advanced.myst](https://github.com/QuantEcon/lecture-python-advanced.myst)
- Enabled for real-world testing and validation
- [Testing issue #261](https://github.com/QuantEcon/lecture-python-advanced.myst/issues/261)
- Comment `@qe-style-checker lecture_name` to test on actual lectures

See [docs/production-testing.md](docs/production-testing.md) for complete testing guide.

### Project Structure

```
action-style-guide/
├── action.yml                 # GitHub Action definition
├── style_checker/            # Main package
│   ├── cli.py               # Local CLI entry point (qestyle)
│   ├── action.py            # GitHub Action entry point
│   ├── reviewer.py          # LLM review engine (shared)
│   ├── fix_applier.py       # Apply fixes to files (shared)
│   ├── github_handler.py    # GitHub API (action only)
│   ├── prompt_loader.py     # Load prompts + rules (shared)
│   ├── prompts/             # Category-specific prompts
│   └── rules/               # Category-specific rules
├── tests/                    # Test suite
├── examples/                 # Example workflows
└── docs/                     # Documentation
```

## Contributing

Contributions welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## License

MIT License - see [LICENSE](LICENSE) for details.

## Support

- 📚 [QuantEcon Manual](https://manual.quantecon.org)
- 🐛 [Report Issues](https://github.com/QuantEcon/action-style-guide/issues)
- 💬 [Discussions](https://github.com/QuantEcon/action-style-guide/discussions)
