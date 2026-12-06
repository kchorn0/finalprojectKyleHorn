# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file adds the Blackboard Status page (/status). Anyone can view it,
# logged in or not, so users can check Blackboard before submitting a ticket.

# Blueprint groups this page's route; render_template builds the HTML page
from flask import Blueprint, render_template

# get_fhsu_status() does the real work: live API data or the last saved status
from .bb_status import get_fhsu_status

# The blueprint is named "status", so url_for("status.index") builds the /status link
bp = Blueprint("status", __name__)


# /status page (GET only, since it just shows information)
@bp.route("/status")
def index():
    """Show the current status of FHSU's Blackboard components."""
    # Ask bb_status.py for FHSU's status (a dictionary: live, checked_at, components, ...)
    status = get_fhsu_status()
    # Send it to the template, which turns it into the page
    return render_template("status.html", status=status)
