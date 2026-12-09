# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""MCP server that lets Claude Code use the FHSU Blackboard Support Hub.

This file runs on your laptop. Claude Code starts it, reads each
tool's docstring, and calls a tool. Each tool sends ONE request to the
site's JSON API (bbhub/api.py) and hands the JSON reply back to Claude:

    Claude Code -> this MCP server -> /api/... -> the site's database

The 3 tools:
    get_blackboard_status   GET  /api/status
    list_dates              GET  /api/dates
    add_important_date      POST /api/dates

Settings come from a .env file next to this file (never on GitHub):
    BBHUB_URL             where the site is, e.g. http://127.0.0.1:5000
    BBHUB_API_TOKEN       same value as API_TOKEN in instance/config.py
    BBHUB_SITE_USER       dev box password prompt username
    BBHUB_SITE_PASSWORD   dev box password prompt password
The last two stay blank when testing on your laptop.
"""

# --- Imports ----------------------------------------------------------

# logging writes messages without print() (see the warning below)
import logging
# os reads the settings (environment variables)
import os
# sys gives us stderr, where all log messages must go
import sys
# Path builds the path to the .env file next to this script
from pathlib import Path

# requests sends web requests to the site's API (same as MP1 and MP7)
import requests
# load_dotenv copies the settings in .env into environment variables
from dotenv import load_dotenv
# FastMCP turns normal Python functions into MCP tools (same as MP7)
from mcp.server.fastmcp import FastMCP

# --- Logging ----------------------------------------------------------

# IMPORTANT: MCP talks to Claude Code through stdout. Anything printed
# to stdout would break that conversation, so this file never uses
# print() and sends all log messages to stderr (same rule as MP7).
logging.basicConfig(
    # Send log messages to stderr, not stdout
    stream=sys.stderr,
    # Show INFO, WARNING, and ERROR messages (hide DEBUG)
    level=logging.INFO,
    # Start each message with the time, level, and logger name
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
# A named logger, so messages show they came from this server
log = logging.getLogger("fhsu-bbhub")

# --- Settings ---------------------------------------------------------

# Load .env from this script's own folder, because Claude Code may
# start the server from a different folder. override=False means a
# real environment variable always wins over the .env file.
load_dotenv(Path(__file__).resolve().parent / ".env", override=False)

# Where the site is (the laptop address if BBHUB_URL isn't set).
# rstrip("/") removes a trailing slash so URLs never contain "//".
BASE_URL = os.environ.get(
    "BBHUB_URL", "http://127.0.0.1:5000"
).rstrip("/")
# The secret API token (None if it isn't set)
TOKEN = os.environ.get("BBHUB_API_TOKEN")
# The dev box password prompt username (None if it isn't set)
SITE_USER = os.environ.get("BBHUB_SITE_USER")
# The dev box password prompt password (None if it isn't set)
SITE_PASSWORD = os.environ.get("BBHUB_SITE_PASSWORD")

# Headers sent with every request
HEADERS = {
    # Our API token. A request can only have one "Authorization"
    # header and the dev box password prompt uses it, so the token
    # goes in its own header. "or ''" sends an empty value if unset.
    "X-API-Token": TOKEN or "",
    # A browser-style name, because the dev box blocks Python's default
    "User-Agent": "Mozilla/5.0 (FHSU Blackboard Support Hub MCP)",
}

# The dev box login as (username, password), only if a username is
# set. requests turns it into the "Authorization: Basic ..." header
# the password prompt checks. None means "send no login".
AUTH = (SITE_USER, SITE_PASSWORD) if SITE_USER else None

# Give up on any request that takes longer than this many seconds
TIMEOUT = 15

# Warn (but don't crash) if the token is missing
if not TOKEN:
    # The tools still run; the API will answer 401 until it is set
    log.warning("BBHUB_API_TOKEN is not set - API calls will fail.")

# Create the MCP server. "fhsu-bbhub" is the name Claude Code shows.
mcp = FastMCP("fhsu-bbhub")


# --- Helper -----------------------------------------------------------

def call_api(method, path, data=None):
    """Send one request to the site's API and return the reply.

    Never crashes: any problem comes back as {"error": "..."} so
    Claude can explain it to the user.

    Args:
        method: "GET" or "POST".
        path: the API route, e.g. "/api/dates".
        data: a dictionary to send as JSON (only for POST).

    Returns:
        dict: the API's JSON reply, or {"error": ...} on failure.
    """
    # Try the request; a network problem raises an exception
    try:
        # Send it with our headers, the dev box login, and a time limit
        resp = requests.request(
            method,
            BASE_URL + path,
            headers=HEADERS,
            auth=AUTH,
            json=data,
            timeout=TIMEOUT,
        )
    # Any network problem: site not running, wrong address, too slow
    except requests.exceptions.RequestException as exc:
        # Write the real reason to the log (stderr) for debugging
        log.error("Could not reach %s: %s", BASE_URL, exc)
        # Give Claude a short, clear message instead of crashing
        return {
            "error": f"Could not reach the site at {BASE_URL}. "
                     "Is it running?"
        }

    # Try to read the reply as JSON. Our API always sends JSON, but the
    # dev box password prompt sends an HTML page if the login is wrong.
    try:
        # Turn the JSON text into a Python dictionary
        body = resp.json()
    # The reply wasn't JSON
    except ValueError:
        # Use an empty dictionary so the code below still works
        body = {}

    # 200 OK and 201 Created mean it worked
    if resp.status_code in (200, 201):
        # Hand the API's data back to Claude
        return body

    # Anything else is an error. Use the API's own message if it sent
    # one (e.g. "Please choose a category from the list.").
    message = body.get(
        "error", f"The site replied with status {resp.status_code}."
    )
    # Write the failed request and its message to the log
    log.error("%s %s failed: %s %s", method, path, resp.status_code,
              message)
    # Give Claude the message and the status code
    return {"error": message, "status_code": resp.status_code}


# --- Tools ------------------------------------------------------------
# Claude reads each docstring to decide which tool to use and how,
# so the docstrings are written as instructions for Claude.

# @mcp.tool() registers the function below as an MCP tool
@mcp.tool()
def get_blackboard_status() -> dict:
    """Get the live status of the 10 Blackboard services FHSU uses.

    Returns "live" (False if Blackboard's status site couldn't be
    reached), "checked_at", "components" (each with a name and status
    label), and "incidents" (open Blackboard incidents that affect
    FHSU).
    """
    # One GET request to the site's status route
    return call_api("GET", "/api/status")


# @mcp.tool() registers the function below as an MCP tool
@mcp.tool()
def list_dates() -> dict:
    """List FHSU's upcoming important Blackboard dates, soonest first.

    Returns "dates" and "conflicts". A conflict is any date on the
    same day as a "Blackboard Update" (maintenance) date. Call this
    BEFORE add_important_date to check whether the new date would land
    on a maintenance day.
    """
    # One GET request to the site's dates route
    return call_api("GET", "/api/dates")


# @mcp.tool() registers the function below as an MCP tool
@mcp.tool()
def add_important_date(title: str, category: str, day: str, time: str,
                       description: str = "") -> dict:
    """Add an important date to the FHSU Blackboard Support Hub.

    Always show the user the final details and get a clear "yes"
    before calling this. It can't be undone with these tools (edits
    and deletes happen on the website).

    Args:
        title: short, faculty-friendly title, e.g. "Spring 2027
            courses open to students".
        category: exactly one of "Course Creation", "Course Opening",
            "Course Deletion", "Enrollment Update", "Blackboard
            Update", "Other".
        day: the date as YYYY-MM-DD, e.g. "2027-01-19".
        time: the start time in Central Time as 24-hour HH:MM, e.g.
            "08:00" or "17:00".
        description: optional plain-language details for faculty.

    Returns:
        dict: the saved "date" and any maintenance "conflicts" on that
        day, or an "error" message if something was wrong.
    """
    # Build the JSON the API expects (same names as the Add Date form)
    new_date = {
        "title": title,
        "category": category,
        "day": day,
        "time": time,
        "description": description,
    }
    # One POST request that sends the new date to the site
    return call_api("POST", "/api/dates", new_date)


# --- Start the server -------------------------------------------------

# True only when this file is run directly (Claude Code does this),
# not when another file imports it
if __name__ == "__main__":
    # Start the server. "stdio" = talk to Claude Code via stdin/stdout.
    mcp.run(transport="stdio")
