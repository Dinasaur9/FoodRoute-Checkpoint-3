"""
ui.py - Console input and output helpers for FoodRoute.

The ask_* functions keep prompting until the user types something valid, so
the menu options only ever receive clean values. Pressing Enter on an
optional prompt returns None. Typing "q" at any prompt cancels the current
option and goes back to the main menu.
"""

from datetime import date

import db


class Cancelled(Exception):
    """Raised when the user types 'q' to back out of an option."""


def _read(prompt):
    text = input(prompt).strip()
    if text.lower() == "q":
        raise Cancelled
    return text


def ask_text(prompt, optional=False):
    """Ask for a non-empty line of text (or None if optional and blank)."""
    while True:
        text = _read(f"{prompt}: ")
        if text:
            return text
        if optional:
            return None
        print("  Please type something (or q to cancel).")


def ask_int(prompt, optional=False, minimum=None):
    """Ask for a whole number, optionally with a lowest allowed value."""
    while True:
        text = _read(f"{prompt}: ")
        if not text and optional:
            return None
        try:
            value = int(text)
        except ValueError:
            print("  Please enter a whole number.")
            continue
        if minimum is not None and value < minimum:
            print(f"  Please enter a number of at least {minimum}.")
            continue
        return value


def ask_float(prompt, minimum=0.0):
    """Ask for a number that may have decimals (for example hours)."""
    while True:
        try:
            value = float(_read(f"{prompt}: "))
        except ValueError:
            print("  Please enter a number.")
            continue
        if value < minimum:
            print(f"  Please enter a number of at least {minimum}.")
            continue
        return value


def ask_date(prompt, default_today=True):
    """Ask for a date as YYYY-MM-DD. Blank means today if default_today."""
    while True:
        hint = " [Enter = today]" if default_today else ""
        text = _read(f"{prompt} (YYYY-MM-DD){hint}: ")
        if not text and default_today:
            return date.today().isoformat()
        try:
            return date.fromisoformat(text).isoformat()
        except ValueError:
            print("  Please use the format YYYY-MM-DD, for example 2026-12-09.")


def ask_choice(prompt, choices, optional=False):
    """Ask the user to pick one value from a list, by number or by name."""
    for i, choice in enumerate(choices, start=1):
        print(f"  {i}. {choice}")
    while True:
        text = _read(f"{prompt}: ")
        if not text and optional:
            return None
        if text.isdigit() and 1 <= int(text) <= len(choices):
            return choices[int(text) - 1]
        for choice in choices:
            if text.lower() == choice.lower():
                return choice
        print("  Please pick one of the numbers above.")


def ask_id(conn, prompt, table, id_column, label_sql, optional=False):
    """Show a short list of rows from `table`, then ask for one of their ids.

    label_sql is a fixed SELECT written by us (never built from user input)
    that returns (id, description) pairs to show the user. The id the user
    types is checked against the table with a parameterized query.
    """
    _, rows = db.query(conn, label_sql)
    for row in rows:
        print(f"  {row[0]:>4}  {row[1]}")
    while True:
        value = ask_int(prompt, optional=optional)
        if value is None:
            return None
        # table and id_column come from our own code, never from the user.
        _, found = db.query(
            conn, f"SELECT 1 FROM {table} WHERE {id_column} = ?", (value,)
        )
        if found:
            return value
        print(f"  There is no {table} with id {value}.")


def confirm(prompt):
    """Ask a yes/no question. Returns True for yes."""
    return _read(f"{prompt} (y/n): ").lower().startswith("y")


def print_table(columns, rows, empty_message="No matching records."):
    """Print query results as an aligned text table."""
    if not rows:
        print(f"\n  {empty_message}\n")
        return
    cells = [["" if v is None else str(v) for v in row] for row in rows]
    widths = [
        max(len(columns[i]), *(len(r[i]) for r in cells))
        for i in range(len(columns))
    ]
    line = "  " + "-+-".join("-" * w for w in widths)
    print()
    print("  " + " | ".join(c.ljust(w) for c, w in zip(columns, widths)))
    print(line)
    for r in cells:
        print("  " + " | ".join(v.ljust(w) for v, w in zip(r, widths)))
    print(f"\n  ({len(rows)} row{'s' if len(rows) != 1 else ''})\n")
