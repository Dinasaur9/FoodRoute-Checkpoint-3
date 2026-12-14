"""
web.py - Shared pieces for building FoodRoute menu options as web pages.

An option is described with `register(...)`:

    register(bp, number=1, section=..., title=..., sql_type=...,
             description=..., fields=..., run=...)

* `fields` is a list of Field objects (or a function conn -> list, when the
  choices come from the database). They become the form on the page.
* `run(conn, **values)` gets the validated form values and returns a Result.

The form values are checked here before `run` is called: numbers must be
numbers, dates must be real dates, and a dropdown value must be one of the
choices that were offered. The SQL in `run` still binds every value with
"?" placeholders, so user input never becomes part of the SQL text.
"""

import sqlite3
from dataclasses import dataclass, field
from datetime import date

from flask import g, render_template, request

import db

# Every registered option, in menu order. app.py uses this to draw the menu.
MENU = []


# ---------------------------------------------------------------------------
# Connection: one per web request, closed when the request ends.
# ---------------------------------------------------------------------------
def get_conn():
    """Return this request's database connection, opening it if needed."""
    if "conn" not in g:
        g.conn = db.connect()
    return g.conn


def close_conn(_exc=None):
    """Close this request's database connection, if one was opened."""
    conn = g.pop("conn", None)
    if conn is not None:
        conn.close()


# ---------------------------------------------------------------------------
# Form fields
# ---------------------------------------------------------------------------
@dataclass
class Field:
    """One input on an option's form.

    kind:     "text", "int", "float", "date", "select" or "checkbox"
    choices:  for "select", a list of (value, label) pairs
    required: if False, a blank value becomes None
    minimum:  lowest allowed number for "int" / "float"
    default:  value shown when the page first opens ("today" for dates)
    group:    a small heading shown above the first field of each group
              (for example "Item 1"), so long forms stay readable
    filter_by: for "select", the name of another select on the form. Each
              choice is then (value, label, key), and the page only shows the
              choices whose key matches what that other select is set to (for
              example only the chosen food bank's shelf items)
    """

    name: str
    label: str
    kind: str = "text"
    required: bool = True
    choices: list = field(default_factory=list)
    minimum: float = None
    default: object = None
    blank_label: str = "Choose..."
    help: str = ""
    group: str = ""
    filter_by: str = ""


class UserError(Exception):
    """Raised by an option's run() when the input is valid field by field but
    wrong as a whole (for example a donation with no items). The page shows
    the message in place of results; nothing is written to the database."""


def validate(fields, form):
    """Check submitted form data against the fields.

    Returns (values, errors): values maps each field name to a clean Python
    value; errors maps a field name to a message for the user.
    """
    values, errors = {}, {}
    for f in fields:
        if f.kind == "checkbox":
            values[f.name] = f.name in form
            continue

        raw = form.get(f.name, "").strip()
        if raw == "":
            if f.required:
                errors[f.name] = "This is required."
            values[f.name] = None
            continue

        try:
            if f.kind == "int":
                value = int(raw)
            elif f.kind == "float":
                value = float(raw)
            elif f.kind == "date":
                value = date.fromisoformat(raw).isoformat()
            elif f.kind == "select":
                allowed = {str(c[0]): c[0] for c in f.choices}
                if raw not in allowed:
                    raise ValueError
                value = allowed[raw]
            else:
                value = raw
        except ValueError:
            errors[f.name] = {
                "int": "Enter a whole number.",
                "float": "Enter a number.",
                "date": "Enter a real date.",
                "select": "Pick one of the options.",
            }.get(f.kind, "Invalid value.")
            values[f.name] = raw
            continue

        if f.minimum is not None and value < f.minimum:
            errors[f.name] = f"Must be at least {f.minimum}."
        values[f.name] = value
    return values, errors


def initial_values(fields):
    """Default values for the form when the page first opens."""
    out = {}
    for f in fields:
        if f.default == "today":
            out[f.name] = date.today().isoformat()
        else:
            out[f.name] = f.default
    return out


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
@dataclass
class Result:
    """What an option's run() returns.

    message:  a sentence shown above the results (for example "Donation 26
              recorded."), or None
    next_label, next_url: an optional button under the message that leads to
              the next step, for example option 4 with the donation already picked
    columns, rows: a table to show (for example from db.query), or None
    """

    message: str = None
    columns: list = None
    rows: list = None
    empty_message: str = "No matching records."
    next_label: str = None   # an optional button under the message ("Mark it received")
    next_url: str = None     # where that button goes


# ---------------------------------------------------------------------------
# Shared dropdown choices
# ---------------------------------------------------------------------------
def choices(conn, sql, params=()):
    """Run a fixed SELECT that returns (value, label) pairs for a dropdown.

    A third column, if the SELECT has one, is kept as the key a filter_by
    field matches on: (value, label, key).
    """
    _, rows = db.query(conn, sql, params)
    return [tuple(r) for r in rows]


def bank_choices(conn):
    """Return (bank_id, name) pairs for a food bank dropdown, sorted by name."""
    return choices(conn, "SELECT bank_id, name FROM FoodBank ORDER BY name")


# ---------------------------------------------------------------------------
# Registering an option as a page
# ---------------------------------------------------------------------------
def register(bp, number, section, title, sql_type, description,
             fields=None, run=None, owner="", action=None):
    """Add a menu option and its page at /option/<number>.

    Leave `run` as None for an option that is not built yet; its page then
    shows the description and a "not built yet" note. `action` is the
    button's label, a verb and an object ("Show the stock").
    """
    entry = dict(number=number, section=section, title=title,
                 sql_type=sql_type, description=description, owner=owner,
                 action=action,
                 built=run is not None,
                 endpoint=f"{bp.name}.option_{number}")
    MENU.append(entry)
    MENU.sort(key=lambda e: e["number"])

    def view():
        """Show the option's form (GET), or validate it and run the option (POST)."""
        conn = get_conn()
        form_fields = fields(conn) if callable(fields) else (fields or [])
        values, errors = initial_values(form_fields), {}
        # A link can pre-pick a field: /option/4?donation_id=26. The value is only
        # shown in the form; it is checked like any other when the form is sent.
        for f in form_fields:
            if f.name in request.args:
                values[f.name] = request.args[f.name]
        result, error = None, None

        if request.method == "POST" and run is not None:
            values, errors = validate(form_fields, request.form)
            if not errors:
                conn.log.clear()  # only show the SQL this action ran
                try:
                    result = run(conn, **values)
                except UserError as err:
                    error = str(err)
                except sqlite3.Error as err:
                    # db.transaction() has already rolled the change back.
                    error = f"The database refused that change: {err}"

        return render_template(
            "option.html", option=entry, fields=form_fields, values=values,
            errors=errors, result=result, error=error,
            sql_log=conn.log if request.method == "POST" else [],
        )

    bp.add_url_rule(f"/option/{number}", f"option_{number}", view,
                    methods=["GET", "POST"])
