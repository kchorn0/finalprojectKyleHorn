# finalprojectKyleHorn

INF601G - Advanced Programming in Python
Kyle Horn
Final Project

# FHSU Blackboard Support Hub

A Flask web application that gives Fort Hays State University's Blackboard users one place to check Blackboard's live status, see important course dates, and ask support questions, with an MCP server and an Agent Skill that let Claude Code post dates and draft faculty emails for the TILT admin.

> Student project for INF601G – not an official Fort Hays State University website. All users, dates, and questions in the database are made-up sample data.

## Description

The FHSU Blackboard Support Hub has three kinds of users:

- **Visitors** can see the Dashboard, Blackboard's live status, and the important dates list.
- **Logged-in users** (faculty) can also ask a support question and see the answers to their own questions.
- **The admin** (TILT) can add and delete important dates and answer every question.

The site pulls live data from the Blackboard Status API and keeps only the 10 Blackboard services FHSU actually uses. It also flags "maintenance conflicts": any FHSU date that falls on the same day as a scheduled Blackboard update.

For the admin, an MCP server lets Claude Code read the status, list dates, and post new dates through the site's own JSON API. An Agent Skill tells Claude how TILT wants that done: check for conflicts, show a preview, wait for approval, then draft a short faculty email from a fixed template.

## The Problem and Need

At FHSU, Blackboard information is spread across several places. Blackboard's status page lists dozens of services worldwide, most of which FHSU doesn't use, so faculty have a hard time telling whether a problem affects them. Important semester dates (course creation, enrollment, course opening, closing, and deletion) are sent by email and are easy to lose. Questions come in from many directions.

As part of my job in educational technology, I also send faculty an email after each of these events, and when Blackboard has an outage. Each one is written by hand.

This project addresses both sides:

- **For faculty:** one site with FHSU's Blackboard status, upcoming dates, and a simple way to ask a question, plus a link to TILT support.
- **For the TILT admin:** Claude Code, through the MCP server and the skill, checks for maintenance conflicts before a date is posted and turns a posted date or a Blackboard incident into a ready-to-review faculty email. That cuts a repeated writing task down to a quick review.

## Why This API and Framework

**API: Blackboard Status API** (`https://status.blackboard.com/api/v2/summary.json`)
- It's the official, live source for Blackboard's service status, and it's public, with no key needed.
- One call returns every component and open incident.
- Component names repeat across regions (for example, "Blackboard - Institution Page" appears 5 times), so the app matches FHSU's 10 components by their unique API id instead of by name.

**Framework: Flask**
- It uses the same application-factory and blueprint pattern as my earlier Flask mini projects, so each part of the site is a small, separate file.
- It makes it simple to add JSON routes for the MCP server alongside the HTML pages.
- It works with plain `sqlite3` and Flask-Login.

## Features

| Page | Who can use it | What it does |
|---|---|---|
| Dashboard (`/`) | Everyone | SaaS (US) status, next maintenance, conflict warnings, incident alerts, question counts, next 5 dates |
| Status (`/status`) | Everyone | Live status of FHSU's 10 Blackboard services, plus open incidents |
| Dates (`/dates/`) | Everyone | Upcoming and past FHSU Blackboard dates, color-coded by category |
| Add / delete date | Admin | Form to add a date; delete button on each date |
| Questions (`/questions/`) | Logged-in users | Users see their own questions; the admin sees all of them and answers them |
| Ask a question | Logged-in users | Question form, with a link to TILT support for urgent issues |
| Register / Log in / Log out | Everyone | Accounts with hashed passwords; new accounts are always regular users |

Status colors: green = operational, yellow = degraded or partial outage, red = only when a service is actually down, blue = under maintenance.

## How It Works

```
Browser      ->  Flask pages (bbhub/)  ->  SQLite database
Flask        ->  Blackboard Status API (live status and incidents)
Claude Code  ->  Agent Skill (the rules)  ->  MCP server (the tools)
             ->  Flask JSON API (/api/...)  ->  SQLite database
```

**Database (3 tables, `bbhub/schema.sql`):**
- `users`: username, hashed password, and role (`admin` or `user`)
- `important_dates`: title, category, start time (Central Time), and description
- `questions`: who asked, subject, question, status (`Open`/`Answered`), and answer

If the Blackboard Status API can't be reached, the pages show a "can't be reached" message and a link to status.blackboard.com instead of crashing.

## Project Files

- `bbhub/__init__.py`: builds the Flask app and plugs in each blueprint
- `bbhub/schema.sql`: the database tables
- `bbhub/db.py`: database connection and the `init-db` command
- `bbhub/seed.py`: the `seed-db` command that loads realistic sample data
- `bbhub/auth.py`: register, login, logout, and `@admin_required`
- `bbhub/components.py`: FHSU's 10 Blackboard components, matched by API id
- `bbhub/bb_status.py`: calls the Blackboard Status API
- `bbhub/status.py`: the Status page
- `bbhub/dates.py`: Important Dates pages, the Central Time format, the conflict check, and the shared date-form check
- `bbhub/questions.py`: Questions pages
- `bbhub/dashboard.py`: the Dashboard
- `bbhub/api.py`: the token-protected JSON API used by the MCP server
- `bbhub/templates/`: the HTML pages (Bootstrap 5)
- `mcp_server.py`: the MCP server (FastMCP) with 3 tools
- `.mcp.json`: registers the MCP server with Claude Code for this project
- `.claude/skills/fhsu-blackboard-update/SKILL.md`: the Agent Skill
- `.env.example`: template for the MCP server's settings (the real `.env` is git-ignored)
- `requirements.txt`: Python packages

## Getting Started

### Dependencies

- Python 3.10 or newer, and pip
- Internet access (for the Blackboard Status API)
- Claude Code (only for the MCP server and skill)
- All Python packages are in `requirements.txt`: Flask, Flask-Login, requests, mcp, and python-dotenv

Commands are given for Windows (PowerShell) and Linux (bash).

### Installing

1. Clone the repository:
   ```
   git clone https://github.com/kchorn0/finalprojectKyleHorn.git
   cd finalprojectKyleHorn
   ```
2. Create and activate a virtual environment:

   Windows (PowerShell):
   ```
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
   Linux (bash):
   ```
   python3 -m venv venv
   source venv/bin/activate
   ```
3. Install the packages:
   ```
   pip install -r requirements.txt
   ```
   Note: `requirements.txt` pins `mcp==1.30.0`, because mcp version 2 renamed FastMCP.

### Executing program

1. Create the private settings file `instance/config.py`. The `instance/` folder is git-ignored, so these values never go to GitHub. First create the folder (from the project's root folder):

   Windows (PowerShell): `New-Item -ItemType Directory instance`   Linux (bash): `mkdir instance`

   Then generate two random values:
   ```
   python -c "import secrets; print(secrets.token_hex(32))"
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```
   Then create `instance/config.py` with:
   ```python
   SECRET_KEY = "paste-the-first-value-here"
   API_TOKEN = "paste-the-second-value-here"
   ```
2. Create the database and load the sample data. It asks you to type an admin password (hidden, typed twice). The password is never stored in the code.
   ```
   flask --app bbhub seed-db
   ```
3. Run the site:
   ```
   flask --app bbhub run
   ```
   Open http://127.0.0.1:5000. Log in as `admin` with the password you chose, or register a new regular account.

## Deployment (Class Server)

The live site is at: **[https://dev-student10.fhsucyber.com]**

These are the steps I used on the class server (Linux):

1. Connect to the server and open (or attach to) a tmux session, so the site keeps running after I disconnect:
   ```
   tmux new -s work        # or: tmux attach -t work
   ```
2. Clone the repository (or `git pull` to update it), then create the venv and install the packages as in **Installing** above.
3. Create `instance/config.py` on the server with its own `SECRET_KEY` and `API_TOKEN` (the same steps as **Executing program**, step 1).
4. Load the sample data:
   ```
   flask --app bbhub seed-db
   ```
5. Start the site on port 8000, reachable from outside the server (debug mode stays off):
   ```
   flask --app bbhub run --host 0.0.0.0 --port 8000
   ```
6. Detach from tmux with `Ctrl+B`, then `D`. The site keeps running.

To update the site later: `tmux attach -t work`, press `Ctrl+C`, `git pull`, then start it again with the step 5 command.

## JSON API

The MCP server uses three JSON routes. Every request must send the secret token in an `X-API-Token` header. If the token is missing or wrong, the API answers `401`. If no `API_TOKEN` is set, the API stays switched off.

| Route | What it does |
|---|---|
| `GET /api/status` | FHSU's Blackboard status (the same data as the Status page) |
| `GET /api/dates` | Upcoming important dates, plus any maintenance conflicts |
| `POST /api/dates` | Adds a date using the same checks as the Add Date form; the reply includes any conflict on that day |

The token uses its own header instead of `Authorization: Bearer` because the class server's password prompt already uses the `Authorization` header, and a request can only send one. There are no edit or delete routes: changing or removing a date stays a website-only admin action.

## MCP Server

`mcp_server.py` is a FastMCP server that runs on my laptop. Claude Code starts it, and each tool sends one request to the site's JSON API.

| Tool | API route | What it does |
|---|---|---|
| `get_blackboard_status` | `GET /api/status` | Live status of FHSU's 10 Blackboard services and open incidents |
| `list_dates` | `GET /api/dates` | Upcoming dates and conflicts; Claude is told to call this before adding a date |
| `add_important_date` | `POST /api/dates` | Adds a date; Claude is told to confirm the details with the user first |

Errors never crash the server. A missing or wrong token, bad input, or a site that isn't running all come back as a clear message for Claude. All logging goes to stderr, because stdout is reserved for MCP.

**Setup:**
1. Copy the settings template and fill it in:

   Windows: `Copy-Item .env.example .env`   Linux: `cp .env.example .env`

   - `BBHUB_URL`: the site's address (`http://127.0.0.1:5000` locally, or the deployment link)
   - `BBHUB_API_TOKEN`: the same value as `API_TOKEN` in `instance/config.py`
   - `BBHUB_SITE_USER` / `BBHUB_SITE_PASSWORD`: only needed when the site sits behind the class server's password prompt (left blank locally)
2. Open Claude Code in the project folder. `.mcp.json` registers the `fhsu-bbhub` server automatically. Approve it when Claude Code asks.
   - `.mcp.json` uses the Windows path `venv/Scripts/python.exe`. On Mac or Linux, change it to `venv/bin/python`.

## Agent Skill

The skill is `.claude/skills/fhsu-blackboard-update/SKILL.md`. It's a plain-English instruction file that tells Claude how TILT wants the MCP tools used. **The MCP server gives Claude the tools; the skill gives Claude the rules.**

It does two jobs:
1. **Post an important date:**
   - check for duplicates and maintenance conflicts
   - show a short preview
   - warn that posted dates can't be edited or deleted with these tools
   - wait for a clear "yes," then post
   - draft the matching faculty email
2. **Blackboard status:** summarize the status. If there's an incident, draft a short outage email that sticks to the facts.

Every email is from TILT, to faculty only, and uses a fixed template, so it can be reviewed in seconds. The templates cover courses created, faculty enrolled, students enrolled, courses open, courses closed, courses deleted, the monthly Blackboard update, and outages. They include links to TILT support, the Beginning of the Semester Checklist, and the "What's New in Ultra: TILTed Edition" podcast.

**How to use it:** in a Claude Code session in the project folder, type `/fhsu-blackboard-update`, or just ask in plain English, for example:
- "Post that Fall 2027 courses are created on Jul 1, 2027 at 8 AM and draft the faculty email."
- "Check Blackboard status and draft an email."

**How I used it during development:** I tested the skill against the running site while building it. That included posting a test date, catching duplicates, and drafting enrollment and outage emails. I revised it twice. The first version worked but was too wordy to save time, so I rewrote it with a "be brief" rule, fixed email templates, and a short preview-and-confirm step. Then I shortened the outage subject line.

## Demo

With the site running and a Claude Code session open in the project folder:

| Prompt | What happens |
|---|---|
| "What's the current status of FHSU's Blackboard services?" | `get_blackboard_status` returns the 10 services and any open incident |
| "List the upcoming important dates. Are there any conflicts?" | `list_dates` returns the dates and conflicts |
| "Add an important date: 'Spring syllabus review deadline', category Other, on January 7, 2027 at 9:00 AM." | Claude checks `list_dates`, warns it's a maintenance day, asks for approval, posts it with `add_important_date`, and the Dashboard shows the yellow Maintenance conflict banner |
| "Post that Spring 2027 students are enrolled on Jan 12, 2027 at 8 AM and draft the faculty email." | The skill finds it's already posted (no duplicate) and drafts the TILT email with the checklist link |

## Instructor Feedback Log

My outline received positive feedback, with one caution: keep the scope manageable, since a complete core app plus one agentic part is already a full project and a second agentic part is a stretch. Graduate projects require both an MCP server and an Agent Skill, so I kept both and focused the project on its core purpose: helping FHSU faculty and TILT with Blackboard status, important dates, and support. I reviewed each planned feature against that purpose, and cut or simplified anything that added complexity without serving it:

| Change | Why |
|---|---|
| Dropped the Release Notes page and table | The largest extra feature in my outline; the monthly update notice and the TILT podcast link in the skill's emails cover the same need more simply |
| Dropped the FAQ and tools page | The Questions feature and the TILT support link already cover getting help |
| Dropped saved status history, the 30-day uptime card, and the "last known status" fallback | Added a database table and complex code for a small benefit; the site now clearly says when Blackboard's status site can't be reached and links to it |
| Dropped the API's scheduled-maintenance list | Blackboard announces maintenance ahead of time, so FHSU's own "Blackboard Update" dates are the more reliable source for conflict checks |
| Kept the MCP server to 3 focused tools (no question tools, no edit or delete) | Gives Claude only the access it needs (least privilege); editing and deleting stay a website-only admin action |
| Kept the skill to one plain-English file with no scripts | Easy to review, update, and explain |

## Help

- **`ModuleNotFoundError`** (for example, `flask` or `mcp`): the virtual environment isn't activated, or the packages weren't installed. Activate it and run `pip install -r requirements.txt`.
- **`No module named 'mcp.server.fastmcp'`**: mcp version 2 is installed. Run `pip install -r requirements.txt` again to install the pinned version.
- **`no such table: users`**: the database hasn't been created. Run `flask --app bbhub seed-db`.
- **The Status page says Blackboard's status site can't be reached**: check your internet connection, or open https://status.blackboard.com.
- **An MCP tool says "Missing or invalid API token"**: `BBHUB_API_TOKEN` in `.env` doesn't match `API_TOKEN` in `instance/config.py`.
- **An MCP tool says "Could not reach the site"**: the site isn't running, or `BBHUB_URL` in `.env` is wrong.
- **Claude Code doesn't show the `fhsu-bbhub` tools**: start a new Claude Code session from the project folder, and approve the server. On Mac or Linux, fix the Python path in `.mcp.json`.
- **`running scripts is disabled` (Windows)**: run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

## Authors

Kyle Horn (kchorn@mail.fhsu.edu)

## Acknowledgments

- [Blackboard Status page / API](https://status.blackboard.com)
- [Flask tutorial](https://flask.palletsprojects.com/en/stable/tutorial/)
- [Flask-Login](https://flask-login.readthedocs.io/)
- [MCP Python SDK (FastMCP)](https://github.com/modelcontextprotocol/python-sdk)
- [Claude Code documentation: MCP and Skills](https://docs.claude.com/en/docs/claude-code)
- [Bootstrap 5](https://getbootstrap.com/)
- My earlier mini projects: MP5 (the Flask and SQLite pattern) and MP7 (the FastMCP server pattern)

## AI Usage

**What I personally did:**
- **Defined the problem from my own work in educational technology:** the need for one place for Blackboard status, important dates, and questions, and the faculty emails TILT sends after each Blackboard event and outage.
- **Planned the project in small steps** and designed each feature before it was built: the pages, user roles, database tables, dashboard contents, JSON API, MCP tools, and skill workflow.
- **Chose the Blackboard Status API and FHSU's 10 components** and their display order, chose the date categories (including adding "Enrollment Update"), and wrote the sample important dates based on a real semester cycle.
- **Made the design decisions:** red only when a service is down, a Home link, the TILT support link, the scope cuts in the Instructor Feedback Log, and an MCP server that can read and add but not edit or delete.
- **Wrote the real-world content of the skill:** emails from TILT to faculty only, which events get which email, and the checklist and podcast links.
- **Reviewed every file and every change before committing it,** and made all git commits and pushes myself.
- **Created and managed my own secrets** (`SECRET_KEY`, API token, admin password) in git-ignored files or at a hidden prompt.
- **Ran the live MCP and skill tests in Claude Code** and deployed the site to the class server.

**What AI helped with:** I used Claude Code as a pair-programming assistant. Working from my plans and the designs I approved, it generated the code for each part of the app: the Flask blueprints, database code, Blackboard Status API integration, JSON API, MCP server, and the first draft of the skill. It ran tests at each step (pages, forms, API responses, and MCP tool calls) so I could confirm each piece worked before moving on. It also checked the code against PEP 8 and PEP 257 and added line-by-line comments and docstrings to meet those guidelines.

**What I changed or modified from the AI's output:**
- The first status colors showed minor incidents in red. I had them changed so red only means a service is down.
- I removed features to keep the scope focused: release notes, status history and uptime, API maintenance, and question routes in the API.
- I reordered the Blackboard components and added the "Enrollment Update" category.
- When I tested the first version of the skill, its replies were too wordy and its emails changed every time. I had it rewritten with a "be brief" rule, fixed TILT email templates, faculty-only wording, and a required preview-and-confirm step before anything is posted. Then I added the real checklist and podcast links and shortened the outage email subject line.
- After finding that posted dates can't be edited through the MCP server, I added a rule that Claude must confirm the title, category, time, and description before posting, and must never edit the database directly.
- When the newest `mcp` package turned out to have renamed FastMCP, I pinned version 1.30.0 to keep the course's FastMCP code.
- AI helped draft this README, which I reviewed and edited.
