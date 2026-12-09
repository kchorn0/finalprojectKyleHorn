# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Add a "seed-db" terminal command that loads SAMPLE data.

It fills the database with realistic sample data so the site and
dashboard look populated for the demo. Every name, date, and question
here is made up. No real user data is used. Running it again wipes the
database and reloads the exact same data.

How to run it:  flask --app bbhub seed-db
It asks for an admin password (hidden, typed twice) before loading.
"""

# --- Imports ----------------------------------------------------------

# secrets makes random, unguessable values; used for the sample
# faculty passwords so nobody can ever log in as those fake accounts
import secrets

# click is the library Flask uses to make terminal commands
import click
# generate_password_hash scrambles a password one-way, so the database
# only stores the scrambled version, never the real password
from werkzeug.security import generate_password_hash

# get_db opens the database connection; init_db empties and rebuilds
# the tables ("." means "from this same bbhub package")
from .db import get_db, init_db

# --- Sample data ------------------------------------------------------
# These lists are the fake data, written out like spreadsheet rows.
# To change the sample data, edit these lists; the command stays the
# same. (Long text is split over two lines; Python joins strings that
# sit next to each other inside parentheses.)

# Sample faculty usernames. They only exist as authors of questions.
FACULTY = ["dr.morgan", "prof.lane", "dr.ellis", "prof.reyes"]

# Important dates. Each row is (title, category, starts_at,
# description). starts_at is Central Time, written "YYYY-MM-DD HH:MM"
# so the dates sort correctly. category must be one of the categories
# allowed in schema.sql.
IMPORTANT_DATES = [
    # December 2026: end of the Fall semester
    ("Delete Fall 2026 master shells", "Course Deletion",
     "2026-12-14 08:00",
     "Fall 2026 master shells are deleted. Copy anything you want to "
     "keep into a new shell before this date."),
    ("Create Intersession and Spring 2027 courses", "Course Creation",
     "2026-12-15 08:00",
     "Intersession and Spring 2027 Blackboard courses are created."),
    ("Close all Fall 2026 courses", "Other", "2026-12-15 17:00",
     "Fall 2026 courses close to students. Instructors can still see "
     "them for grading and records."),
    ("Enroll faculty in Spring and Intersession 2027 courses",
     "Enrollment Update", "2026-12-16 08:00",
     "Instructors are added to their Spring and Intersession 2027 "
     "courses so they can start building."),
    ("Enroll Intersession 2027 students", "Enrollment Update",
     "2026-12-21 08:00",
     "Students are enrolled in their Intersession 2027 courses."),
    ("Intersession 2027 courses open", "Course Opening",
     "2026-12-28 08:00",
     "Intersession 2027 courses should be open to students."),
    # January 2027: start of the Spring semester
    ("Blackboard update maintenance window", "Blackboard Update",
     "2027-01-07 22:00",
     "Blackboard may be unavailable for up to 4 hours while the "
     "monthly update is applied."),
    ("Enroll Spring 2027 students", "Enrollment Update",
     "2027-01-12 08:00",
     "Students are enrolled in their Spring 2027 courses."),
    ("Blackboard Ultra workshop for course preparation", "Other",
     "2027-01-13 13:00",
     "Optional one-hour session on getting your Ultra course ready "
     "for the semester."),
    ("Spring 2027 courses open to students", "Course Opening",
     "2027-01-19 08:00",
     "Spring 2027 courses should be open to students."),
]

# Questions. Each row is (username, subject, body, status, answer,
# created). username must be one of FACULTY above. Open questions have
# no answer yet (None).
QUESTIONS = [
    # Answered questions
    ("dr.morgan", "How do I copy my Fall course into Spring?",
     "I want to reuse my Fall course content in my Spring section.",
     "Answered",
     "Open your Spring course and use Copy Content to bring in items "
     "from your Fall course.",
     "2026-11-18 09:15:00"),
    ("prof.lane", "Students can't see my test",
     "I published a test, but my students say it isn't showing up.",
     "Answered",
     "Check that the test is set to Visible and that its release "
     "conditions are not hiding it.",
     "2026-11-20 14:02:00"),
    ("dr.ellis", "SafeAssign report not loading",
     "The originality report spins and never loads.",
     "Answered",
     "SafeAssign had scheduled maintenance that day. Please try "
     "again; it is working now.",
     "2026-11-22 10:30:00"),
    ("prof.reyes", "Can I extend a deadline for one student?",
     "One student needs two extra days on an assignment.",
     "Answered",
     "Yes. Add an exception for that student in the assignment's "
     "settings.",
     "2026-11-24 16:45:00"),
    # Open questions (no answer yet)
    ("dr.morgan", "When will Spring courses be available?",
     "I'd like to start building my Spring course over break.",
     "Open", None, "2026-12-01 08:20:00"),
    ("prof.lane", "Low Ally score on my syllabus",
     "Ally gives my syllabus PDF a low score. What should I fix "
     "first?",
     "Open", None, "2026-12-02 11:05:00"),
    ("dr.ellis", "Gradebook column missing after copy",
     "After copying my course, one gradebook column is gone.",
     "Open", None, "2026-12-03 13:40:00"),
    ("prof.reyes", "Mobile app not showing announcements",
     "Students say announcements don't appear in the Blackboard app.",
     "Open", None, "2026-12-04 09:55:00"),
]


# --- The seed-db command ----------------------------------------------

# Chunk 1: make the function below a terminal command named "seed-db",
# so it runs with: flask --app bbhub seed-db
@click.command("seed-db")
# The command needs an admin password. If it isn't typed on the command
# line, click asks for it: prompt=True asks "Admin password:",
# hide_input=True hides what you type, and confirmation_prompt=True
# asks twice to catch typos. The real password is never in this file.
@click.option("--admin-password", prompt=True, hide_input=True,
              confirmation_prompt=True,
              help="Password for the admin account.")
def seed_db_command(admin_password):
    """Wipe the database and load the sample data.

    Args:
        admin_password: the password typed at the prompt.
    """
    # Chunk 2: start fresh. init_db() runs schema.sql, which deletes
    # every table and rebuilds them empty, so running the seed twice
    # never creates duplicates.
    init_db()
    # Open the database connection so we can send it SQL
    db = get_db()

    # Chunk 3: create the accounts.
    # Add the admin. Each ? is a blank filled in, in order, by the
    # values in the tuple. Using ? instead of pasting values into the
    # SQL text is what protects against SQL injection.
    db.execute(
        # The SQL with two blanks; role is set to 'admin' directly
        "INSERT INTO users (username, password, role) "
        "VALUES (?, ?, 'admin')",
        # First ? = "admin"; second ? = the hashed password
        ("admin", generate_password_hash(admin_password)),
    )

    # Run the same kind of INSERT once for each fake faculty username
    for username in FACULTY:
        # Add one regular user
        db.execute(
            # The SQL with two blanks; role is 'user'
            "INSERT INTO users (username, password, role) "
            "VALUES (?, ?, 'user')",
            # token_urlsafe(16) makes a long random password nobody
            # ever sees, so nobody can log in as these accounts
            (username, generate_password_hash(secrets.token_urlsafe(16))),
        )

    # Chunk 4: add the important dates. executemany runs the INSERT
    # once for every row in the list; each row's 4 values fill the 4
    # blanks in order (title, category, starts_at, description).
    db.executemany(
        # The SQL with four blanks
        "INSERT INTO important_dates "
        "(title, category, starts_at, description) VALUES (?, ?, ?, ?)",
        # The list of rows to insert
        IMPORTANT_DATES,
    )

    # Chunk 5: add the questions. The questions table stores WHO asked
    # as a user id number (the foreign key), not a username, so each
    # question needs one extra lookup. This line also "unpacks" each
    # row into 6 separate variables.
    for username, subject, body, status, answer, created in QUESTIONS:
        # Look up the asker's id. fetchone() gets the single matching
        # row, and ["id"] reads its id column.
        user_id = db.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()["id"]
        # Insert the question using that id
        db.execute(
            # The SQL with six blanks
            "INSERT INTO questions "
            "(user_id, subject, body, status, answer, created)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            # The values that fill the blanks, in order
            (user_id, subject, body, status, answer, created),
        )

    # Chunk 6: save. Nothing above is saved until commit(). If anything
    # failed halfway, nothing would be saved at all (all or nothing).
    db.commit()
    # Print a "done" message in the terminal
    click.echo("Seeded the database with sample data.")
