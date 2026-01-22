# Project Instructions for Claude Code

When working on this Python project, first read:
- `.claude/skills/python-dev/SKILL.md`

## Key Rules
1. Always create `requirements.txt` before installing packages
2. Always use virtual environment
3. Always handle exceptions on I/O operations
4. Always use type hints
5. Always validate input
6. Always create tests in `tests/` directory

## Validation (Runs Automatically)

When you finish working, these checks run automatically:
1. ✅ requirements.txt exists
2. ✅ Syntax check on all .py files
3. ✅ Import check (catches missing dependencies)
4. ✅ --help check (CLI works)
5. ✅ Test check (pytest runs)

**If any check fails, fix it before marking complete.**

## Project: YouTube Channel Video Extractor

Extract video metadata from YouTube channels without using the official API.

### Stack
- Python 3.9+
- scrapetube (channel video listing)
- yt-dlp (optional, metadata enrichment)
- pytest (testing)
- argparse (CLI)

### Commands
```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Run
python main.py @mkbhd --limit 10
python main.py @mkbhd -f json -o videos.json

# Test
pytest tests/ -v
```
