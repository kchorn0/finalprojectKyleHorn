# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file is the MCP server that lets Claude Code use the FHSU Blackboard Support Hub.
# It runs on your laptop. Claude Code starts it, reads each tool's description, and
# calls a tool. Each tool sends ONE request to the site's JSON API (bbhub/api.py)
# and hands the JSON reply back to Claude:
#
#   Claude Code -> this MCP server -> /api/... on the site -> the site's database
#
# The 3 tools:
#   get_blackboard_status   GET  /api/status
#   list_dates              GET  /api/dates
#   add_important_date      POST /api/dates
#
# Settings come from a .env file next to this file (never pushed to GitHub):
#   BBHUB_URL             where the site is, e.g. http://127.0.0.1:5000
#   BBHUB_API_TOKEN       the same API_TOKEN that's in the site's instance/config.py
#   BBHUB_SITE_USER       dev box password prompt username (blank when testing locally)
#   BBHUB_SITE_PASSWORD   dev box password prompt password (blank when testing locally)

# --- Imports -------------------------------------------------------------------

# logging writes messages without using print() (see the warning below)
import logging

# os reads the settings (environment variables)
import os

# sys gives us stderr, where all log messages must go
import sys

# Path finds the .env file next to this script
from pathlib import Path

# requests sends the web requests to the site's API (same as MP1 and MP7)
import requests

# load_dotenv copies the settings in .env into environment variables
from dotenv import load_dotenv

# FastMCP turns normal Python functions into MCP tools (same as MP7)
from mcp.server.fastmcp import FastMCP

# --- Logging -------------------------------------------------------------------

# IMPORTANT: MCP talks to Claude Code through stdout. Anything printed to stdout
# would break that conversation, so this file never uses print() and sends all
# log messages to stderr instead (same rule as MP7).
logging.basicConfig(stream=sys.stderr, level=logging.INFO,
                    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("fhsu-bbhub")

# --- Settings ------------------------------------------------------------------

# Load .env from this script's own folder, because Claude Code may start the
# server from a different folder. A real environment variable always wins.
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

# Where the site is. rstrip("/") removes a trailing slash so URLs never have "//".
BASE_URL = os.environ.get("BBHUB_URL", "http://127.0.0.1:5000").rstrip("/")

# The secret API token (None if it isn't set)
TOKEN = os.environ.get("BBHUB_API_TOKEN")

# The dev box password prompt login. Both blank when testing on your laptop.
SITE_USER = os.environ.get("BBHUB_SITE_USER")
SITE_PASSWORD = os.environ.get("BBHUB_SITE_PASSWORD")

# Headers sent with every request:
#   X-API-Token  our API token (the dev box password prompt already uses "Authorization")
#   User-Agent   a normal browser-style name, because the dev box blocks Python's default one
HEADERS = {
    "X-API-Token": TOKEN or "",
    "User-Agent": "Mozilla/5.0 (FHSU Blackboard Support Hub MCP)",
}

# Send the dev box login only if one is set. requests turns this into the
# "Authorization: Basic ..." header the password prompt checks.
AUTH = (SITE_USER, SITE_PASSWORD) if SITE_USER else None

# Give up on any request that takes longer than this many seconds
TIMEOUT = 15

# Warn (but don't crash) if the token is missing; the tools will report a 401
if not TOKEN:
    log.warning("BBHUB_API_TOKEN is not set - API calls will fail until it is.")

# Create the MCP server. "fhsu-bbhub" is the name Claude Code shows.
mcp = FastMCP("fhsu-bbhub")


# --- Helper --------------------------------------------------------------------

def call_api(method, path, data=None):
    """Send one request to the site's API and return the JSON reply as a dictionary.

    method  "GET" or "POST"
    path    the API route, e.g. "/api/dates"
    data    a dictionary to send as JSON (only for POST)

    Never crashes: any problem comes back as {"error": "..."} so Claude can explain it.
    """
    try:
        # Send the request with our headers, the dev box login, and a time limit
        resp = requests.request(method, BASE_URL + path, headers=HEADERS, auth=AUTH,
                                json=data, timeout=TIMEOUT)
    # RequestException = any network problem (site not running, wrong address, too slow)
    except requests.exceptions.RequestException as exc:
        log.error("Could not reach %s: %s", BASE_URL, exc)
        return {"error": f"Could not reach the site at {BASE_URL}. Is it running?"}

    # Try to read the reply as JSON. Our API always sends JSON, but the dev box
    # password prompt sends an HTML page if the site login is wrong.
    try:
        body = resp.json()
    except ValueError:
        body = {}

    # 200 OK and 201 Created mean it worked: return the API's data
    if resp.status_code in (200, 201):
        return body

    # Anything else is an error. Use the API's own message if it sent one
    # (for example "Please choose a category from the list.").
    message = body.get("error", f"The site replied with status {resp.status_code}.")
    log.error("%s %s failed: %s %s", method, path, resp.status_code, message)
    return {"error": message, "status_code": resp.status_code}


# --- Tools ---------------------------------------------------------------------
# Claude reads each docstring to decide which tool to use and how to use it,
# so the docstrings are written as instructions for Claude.

@mcp.tool()
def get_blackboard_status() -> dict:
    """Get the live status of the 10 Blackboard services FHSU uses.

    Returns "live" (False if Blackboard's status site couldn't be reached),
    "checked_at", "components" (each with a name and status label), and
    "incidents" (open Blackboard incidents that affect FHSU).
    """
    return call_api("GET", "/api/status")


@mcp.tool()
def list_dates() -> dict:
    """List FHSU's upcoming important Blackboard dates, soonest first.

    Returns "dates" and "conflicts". A conflict is any date on the same day as a
    "Blackboard Update" (maintenance) date. Call this BEFORE add_important_date
    to check whether the new date would land on a maintenance day.
    """
    return call_api("GET", "/api/dates")


@mcp.tool()
def add_important_date(title: str, category: str, day: str, time: str,
                       description: str = "") -> dict:
    """Add an important date to the FHSU Blackboard Support Hub.

    Always show the user the final details and get a clear "yes" before calling
    this. It can't be undone with these tools (edits and deletes happen on the website).

    Args:
        title: short, faculty-friendly title, e.g. "Spring 2027 courses open to students"
        category: exactly one of: "Course Creation", "Course Opening", "Course Deletion",
            "Enrollment Update", "Blackboard Update", "Other"
        day: the date as YYYY-MM-DD, e.g. "2027-01-19"
        time: the start time in Central Time as 24-hour HH:MM, e.g. "08:00" or "17:00"
        description: optional plain-language details for faculty

    Returns the saved "date" and any maintenance "conflicts" on that day,
    or an "error" message if something was wrong.
    """
    # Build the JSON the API expects (same field names as the Add Date form)
    new_date = {"title": title, "category": category, "day": day,
                "time": time, "description": description}
    return call_api("POST", "/api/dates", new_date)


# --- Start the server ------------------------------------------------------------

# Only runs when this file is started directly (Claude Code does this).
# transport="stdio" means it talks to Claude Code through stdin/stdout.
if __name__ == "__main__":
    mcp.run(transport="stdio")
