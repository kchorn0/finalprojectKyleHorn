# INF601G - Advanced Programming in Python
# Kyle Horn
# Final Project

"""Add the Questions pages.

/questions/              logged-in users see their own questions; the
                         admin sees all of them
/questions/ask           logged-in users: form to ask a question
/questions/<id>/answer   admin only: answer a question (POST only)
"""

# Blueprint groups these routes; flash shows a one-time message;
# redirect sends the browser to another page; render_template builds a
# page; request holds the form; url_for builds a URL from a function
# name
from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
# current_user is whoever is logged in; login_required blocks
# visitors who aren't
from flask_login import current_user, login_required

# admin_required (from auth.py) blocks everyone except the admin
from .auth import admin_required
# get_db opens the database connection (from db.py)
from .db import get_db

# All of these pages live under /questions
bp = Blueprint("questions", __name__, url_prefix="/questions")

# Longest subject we accept, so nobody can paste huge text
MAX_SUBJECT = 200
# Longest question we accept
MAX_BODY = 2000


# /questions/ page
@bp.route("/")
# Must be logged in
@login_required
def index():
    """Show all questions to the admin, only your own to everyone else."""
    # Open the database connection
    db = get_db()

    # The admin sees every question
    if current_user.is_admin:
        # JOIN adds the asker's username from the users table.
        # ORDER BY: Open before Answered ('Open' comes after 'Answered'
        # alphabetically, so DESC puts Open first), then newest first.
        rows = db.execute(
            "SELECT questions.*, users.username FROM questions"
            " JOIN users ON users.id = questions.user_id"
            " ORDER BY questions.status DESC, questions.created DESC"
        ).fetchall()
    # Everyone else sees only their own questions
    else:
        # Filtering by current_user.id is what keeps users from ever
        # seeing each other's questions. Newest first.
        rows = db.execute(
            "SELECT * FROM questions WHERE user_id = ?"
            " ORDER BY created DESC",
            (current_user.id,),
        ).fetchall()

    # Send the list of questions to the template
    return render_template("questions/index.html", questions=rows)


# /questions/ask. GET = show the form, POST = the form was submitted.
@bp.route("/ask", methods=("GET", "POST"))
# Must be logged in
@login_required
def ask():
    """Let a logged-in user ask a question."""
    # Only process the form when it was submitted
    if request.method == "POST":
        # The typed subject, without spaces at the ends
        subject = request.form["subject"].strip()
        # The typed question, without spaces at the ends
        body = request.form["body"].strip()
        # Start with no error; set one if something is wrong
        error = None

        # Both fields are required
        if not subject or not body:
            # Remember the error
            error = "Please fill in both the subject and your question."
        # The subject is too long (len() counts characters)
        elif len(subject) > MAX_SUBJECT:
            # Remember the error
            error = f"Please keep the subject under {MAX_SUBJECT} characters."
        # The question is too long
        elif len(body) > MAX_BODY:
            # Remember the error
            error = f"Please keep your question under {MAX_BODY} characters."

        # Only save if there were no errors
        if error is None:
            # Open the database connection
            db = get_db()
            # Save it as the logged-in user's question. status and
            # created use their DEFAULTs from schema.sql ('Open' and
            # the current time). ? placeholders prevent SQL injection.
            db.execute(
                "INSERT INTO questions (user_id, subject, body)"
                " VALUES (?, ?, ?)",
                (current_user.id, subject, body),
            )
            # Actually save the new row
            db.commit()
            # Green message
            flash("Your question was sent. You'll see the answer here.",
                  "success")
            # Go to the list, where the answer will appear
            return redirect(url_for("questions.index"))

        # Something was wrong: show the error as a red alert
        flash(error, "danger")

    # GET request (or a failed POST): show the form
    return render_template("questions/ask.html")


# /questions/<id>/answer. POST only (it changes data).
# <int:question_id> takes the number from the URL,
# e.g. /questions/5/answer -> 5
@bp.route("/<int:question_id>/answer", methods=("POST",))
# Admin only
@admin_required
def answer(question_id):
    """Save the admin's answer and mark the question Answered.

    Args:
        question_id: the id of the question, from the URL.
    """
    # The answer typed into that question's answer box
    answer_text = request.form["answer"].strip()

    # An empty answer isn't allowed
    if not answer_text:
        # Red error message
        flash("The answer can't be empty.", "danger")
    # The answer has text
    else:
        # Open the database connection
        db = get_db()
        # Update just this question: save the answer and change the
        # status
        db.execute(
            "UPDATE questions SET answer = ?, status = 'Answered'"
            " WHERE id = ?",
            (answer_text, question_id),
        )
        # Actually save the change
        db.commit()
        # Green message
        flash("Answer saved.", "success")

    # Either way, go back to the list
    return redirect(url_for("questions.index"))
