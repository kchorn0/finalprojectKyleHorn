# INF601 - Advanced Programming in Python
# Kyle Horn
# Final Project

# This file adds a "seed-db" terminal command that fills the database with
# realistic SAMPLE data, so the site and dashboard look populated for the demo.
# Every name, date, and question here is made up. No real user data is used.
# Running it again wipes the database and reloads the exact same data.
#
# How to run it:  flask --app bbhub seed-db
# It asks for an admin password (hidden, typed twice) before loading the data.

# --- Imports -----------------------------------------------------------------

# date gives us today's date; timedelta lets us subtract days from it
# (we use both to build the last 30 days of status history)
from datetime import date, timedelta

# secrets makes random, unguessable values; we use it for the sample
# faculty passwords so nobody can ever log in as those fake accounts
import secrets

# click is the library Flask uses to make terminal commands (db.py uses it too)
import click

# generate_password_hash scrambles a password one-way, so the database
# only ever stores the scrambled version, never the real password
from werkzeug.security import generate_password_hash

# get_db opens the database connection; init_db empties and rebuilds the tables
# (the "." means "from this same bbhub package")
from .db import get_db, init_db

# The dictionary of FHSU's 10 Blackboard components: {API id: display name}
from .components import FHSU_COMPONENTS


# --- Sample data ---------------------------------------------------------------
# These lists are just the fake data, written out like rows in a spreadsheet.
# To change the sample data, edit these lists. The command below does not change.

# Sample faculty usernames. They only exist as the authors of sample questions.
FACULTY = ["dr.morgan", "prof.lane", "dr.ellis", "prof.reyes"]

# Important dates. Each row is: (title, category, starts_at, description)
# starts_at is Central Time, written "YYYY-MM-DD HH:MM" so the dates sort correctly.
# category must be one of the categories allowed in schema.sql.
IMPORTANT_DATES = [
    ("Delete Fall 2026 master shells", "Course Deletion", "2026-12-14 08:00",
     "Fall 2026 master shells are deleted. Copy anything you want to keep into a new shell before this date."),
    ("Create Intersession and Spring 2027 courses", "Course Creation", "2026-12-15 08:00",
     "Intersession and Spring 2027 Blackboard courses are created."),
    ("Close all Fall 2026 courses", "Other", "2026-12-15 17:00",
     "Fall 2026 courses close to students. Instructors can still see them for grading and records."),
    ("Enroll faculty in Spring and Intersession 2027 courses", "Enrollment Update", "2026-12-16 08:00",
     "Instructors are added to their Spring and Intersession 2027 courses so they can start building."),
    ("Enroll Intersession 2027 students", "Enrollment Update", "2026-12-21 08:00",
     "Students are enrolled in their Intersession 2027 courses."),
    ("Intersession 2027 courses open", "Course Opening", "2026-12-28 08:00",
     "Intersession 2027 courses should be open to students."),
    ("Blackboard update maintenance window", "Blackboard Update", "2027-01-07 22:00",
     "Blackboard may be unavailable for up to 4 hours while the monthly update is applied."),
    ("Enroll Spring 2027 students", "Enrollment Update", "2027-01-12 08:00",
     "Students are enrolled in their Spring 2027 courses."),
    ("Blackboard Ultra workshop for course preparation", "Other", "2027-01-13 13:00",
     "Optional one-hour session on getting your Ultra course ready for the semester."),
    ("Spring 2027 courses open to students", "Course Opening", "2027-01-19 08:00",
     "Spring 2027 courses should be open to students."),
]

# Release notes. Each row is: (title, release_date, summary, decision)
# decision must be "On", "Off", or "Under Review" (enforced in schema.sql).
RELEASE_NOTES = [
    ("3900.34 - Rubrics for graded discussions", "2026-09-17",
     "Instructors can attach a rubric when grading a discussion.", "On"),
    ("3900.36 - Student progress tracking", "2026-10-15",
     "Lets students mark content as done. Turned off to avoid confusion with existing completion rules.", "Off"),
    ("3900.38 - Course activity report export", "2026-11-12",
     "Instructors can download course activity as a spreadsheet.", "On"),
    ("3900.38 - AI test question generator", "2026-11-12",
     "Suggests test questions from course content. Being reviewed for accuracy and accessibility first.", "Under Review"),
]

# Questions. Each row is: (username, subject, body, status, answer, created)
# username must be one of the FACULTY above. Open questions have no answer yet (None).
QUESTIONS = [
    ("dr.morgan", "How do I copy my Fall course into Spring?",
     "I want to reuse my Fall course content in my Spring section.",
     "Answered", "Open your Spring course and use Copy Content to bring in items from your Fall course.",
     "2026-11-18 09:15:00"),
    ("prof.lane", "Students can't see my test",
     "I published a test, but my students say it isn't showing up.",
     "Answered", "Check that the test is set to Visible and that its release conditions are not hiding it.",
     "2026-11-20 14:02:00"),
    ("dr.ellis", "SafeAssign report not loading",
     "The originality report spins and never loads.",
     "Answered", "SafeAssign had scheduled maintenance that day. Please try again; it is working now.",
     "2026-11-22 10:30:00"),
    ("prof.reyes", "Can I extend a deadline for one student?",
     "One student needs two extra days on an assignment.",
     "Answered", "Yes. Add an exception for that student in the assignment's settings.",
     "2026-11-24 16:45:00"),
    ("dr.morgan", "When will Spring courses be available?",
     "I'd like to start building my Spring course over break.",
     "Open", None, "2026-12-01 08:20:00"),
    ("prof.lane", "Low Ally score on my syllabus",
     "Ally gives my syllabus PDF a low score. What should I fix first?",
     "Open", None, "2026-12-02 11:05:00"),
    ("dr.ellis", "Gradebook column missing after copy",
     "After copying my course, one gradebook column is gone.",
     "Open", None, "2026-12-03 13:40:00"),
    ("prof.reyes", "Mobile app not showing announcements",
     "Students say announcements don't appear in the Blackboard app.",
     "Open", None, "2026-12-04 09:55:00"),
]

# Made-up incidents for the status history.
# Key = how many days ago it happened.
# Value = {component id: the status that component had that day}.
# Every component NOT listed here was "operational" that day.
INCIDENTS = {
    20: {"1y8dvtyh3j0l": "under_maintenance"},       # SafeAssign
    12: {"5phdkkhqhvk1": "major_outage",              # Blackboard - SaaS (US)
         "s92ztfgrgm4t": "partial_outage"},           # Blackboard - Mobile Services (Americas)
    5: {"r1k7txgh9495": "degraded_performance"},      # Ally - North America
}


# --- The seed-db command ------------------------------------------------------

# Chunk 1: make this function a terminal command named "seed-db",
# so it runs with: flask --app bbhub seed-db
@click.command("seed-db")
# The command needs an admin password. If you don't type one on the command line,
# click asks for it: prompt=True asks "Admin password:", hide_input=True hides what
# you type, and confirmation_prompt=True asks twice to catch typos.
# This way the real password is never written in this file or pushed to GitHub.
@click.option("--admin-password", prompt=True, hide_input=True,
              confirmation_prompt=True, help="Password for the admin account.")
# Whatever you type arrives here as the admin_password variable
def seed_db_command(admin_password):
    """Terminal command: wipe the database and load the sample data."""

    # Chunk 2: start fresh.
    # init_db() runs schema.sql, which deletes every table and rebuilds them empty,
    # so running the seed twice never creates duplicates.
    init_db()
    # Open the database connection and call it db so we can send it SQL
    db = get_db()

    # Chunk 3: create the accounts.
    # Add one row to users for the admin (you). Each ? is a blank that is filled in,
    # in order, by the values in the tuple below. Using ? instead of pasting values
    # into the SQL text is what protects against SQL injection.
    db.execute(
        "INSERT INTO users (username, password, role) VALUES (?, ?, 'admin')",
        # First ? = "admin"; second ? = the scrambled (hashed) version of your password
        ("admin", generate_password_hash(admin_password)),
    )

    # Run the same INSERT once for each fake faculty username
    for username in FACULTY:
        db.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, 'user')",
            # token_urlsafe(16) makes a long random password nobody ever sees,
            # so nobody can log in as these sample accounts
            (username, generate_password_hash(secrets.token_urlsafe(16))),
        )

    # Chunk 4: add the important dates and release notes.
    # executemany runs the INSERT once for every row in the list. Each row's 4 values
    # fill the 4 ? blanks in order (title, category, starts_at, description).
    db.executemany(
        "INSERT INTO important_dates (title, category, starts_at, description) VALUES (?, ?, ?, ?)",
        IMPORTANT_DATES,
    )
    # Same idea for release notes: title, release_date, summary, decision
    db.executemany(
        "INSERT INTO release_notes (title, release_date, summary, decision) VALUES (?, ?, ?, ?)",
        RELEASE_NOTES,
    )

    # Chunk 5: add the questions.
    # The questions table stores WHO asked as a user id number (the foreign key),
    # not a username, so each question needs one extra lookup.
    # This line also "unpacks" each row into 6 separate variables.
    for username, subject, body, status, answer, created in QUESTIONS:
        # Look up the asker's id. fetchone() gets the single matching row,
        # and ["id"] reads its id column.
        user_id = db.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()["id"]
        # Insert the question using that id
        db.execute(
            "INSERT INTO questions (user_id, subject, body, status, answer, created)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, subject, body, status, answer, created),
        )

    # Chunk 6: build 30 days of status history (a loop inside a loop).
    # Counting back from today keeps the history recent whenever the seed is run.
    today = date.today()
    # Outer loop: one pass per day. range(30, 0, -1) counts 30, 29, ... 1 (days ago).
    for days_ago in range(30, 0, -1):
        # Turn "days ago" into an actual calendar date
        day = today - timedelta(days=days_ago)
        # Any made-up incidents for this day. If none, .get() gives an empty dict {}.
        problems = INCIDENTS.get(days_ago, {})
        # Inner loop: one pass per FHSU component (id and display name)
        for component_id, component_name in FHSU_COMPONENTS.items():
            # If this component had a problem that day use that status,
            # otherwise it was "operational"
            status = problems.get(component_id, "operational")
            # Save one row: which component, its status, and that day at 8:00 AM
            db.execute(
                "INSERT INTO status_snapshots (component_id, component_name, status, checked_at)"
                " VALUES (?, ?, ?, ?)",
                (component_id, component_name, status, f"{day} 08:00:00"),
            )

    # Chunk 7: save.
    # Nothing above is saved until commit(). If anything failed halfway,
    # nothing would be saved at all (all or nothing).
    db.commit()
    # Print a "done" message in the terminal
    click.echo("Seeded the database with sample data.")
