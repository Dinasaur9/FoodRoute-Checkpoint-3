"""
emeka_options.py - Distribution and volunteer menu options (options 6-10).
Owner: Emeka Sha

Each option is a `run(conn, **values)` function plus a `register(...)` call
that describes its form. The form values arrive already validated (see
web.py); the SQL binds every one of them with "?" placeholders.
All five options are built.
"""

import sqlite3
from datetime import date

from flask import Blueprint, url_for

import db
from web import Field, Result, UserError, bank_choices, choices, register

bp = Blueprint("emeka", __name__)
SECTION = "Distributions and volunteers"
OWNER = "Emeka"


# ---------------------------------------------------------------------------
# 6. Schedule a distribution
# ---------------------------------------------------------------------------
MAX_ITEMS = 4  # item rows on the form; a distribution needs at least one
METHODS = ["Pickup", "Delivery", "Mobile Pantry"]


def schedule_fields(conn):
    """Form for option 6: food bank, household, date, method, and up to MAX_ITEMS shelf items."""
    recipients = choices(
        conn,
        "SELECT recipient_id, name || ' (household of ' || household_size || ')' "
        "FROM Recipient ORDER BY name",
    )
    # Only food that is on a shelf and still in date can be handed out. The
    # third column is the food bank: the page only lists the chosen bank's
    # food (filter_by). trg_IncludesCheckStock still refuses another bank's
    # food if it is sent anyway.
    stock = choices(
        conn,
        """
        SELECT inventory_id,
               food_bank || ': ' || food_item || ', ' || quantity || ' ' || unit
               || ' left, use by ' || expiration_date,
               bank_id
        FROM InventoryDetails
        WHERE quantity > 0 AND label <> 'Expired'
        ORDER BY food_bank, food_item
        """,
    )
    fields = [
        Field("bank_id", "Food bank handing it out", "select", choices=bank_choices(conn)),
        Field("recipient_id", "Household", "select", choices=recipients),
        Field("distribution_date", "Date", "date", default="today"),
        Field("method", "Method", "select", choices=[(m, m) for m in METHODS]),
    ]
    for n in range(1, MAX_ITEMS + 1):
        first = n == 1
        group = f"Item {n}" + ("" if first else " (optional)")
        fields += [
            Field(f"inv{n}_id", "Food on the shelf", "select", required=first,
                  choices=stock, group=group, filter_by="bank_id"),
            Field(f"inv{n}_qty", "Quantity", "int", required=first, minimum=1,
                  group=group),
        ]
    return fields


def schedule_distribution(conn, bank_id, recipient_id, distribution_date, method,
                          **item_values):
    """Option 6: insert a Scheduled Distribution and its Includes rows in one transaction.

    The Includes triggers check and deduct the stock; if any item is refused,
    the whole distribution is rolled back. Raises UserError for a bad method,
    a past date, a half-filled item row, or a duplicate item.
    """
    if method not in METHODS:
        raise UserError("Choose Pickup, Delivery or Mobile Pantry.")
    if distribution_date < date.today().isoformat():
        raise UserError("A distribution can't be scheduled in the past.")

    # Collect the item rows the user filled in, and check each is complete.
    items = []
    for n in range(1, MAX_ITEMS + 1):
        inv_id, qty = item_values[f"inv{n}_id"], item_values[f"inv{n}_qty"]
        if inv_id is None and qty is None:
            continue
        if inv_id is None or qty is None:
            raise UserError(f"Item {n} needs both the food and a quantity.")
        items.append((inv_id, qty))
    inv_ids = [i[0] for i in items]
    if len(inv_ids) != len(set(inv_ids)):
        raise UserError("The same shelf item is listed twice. Put the total on one row.")

    # One transaction: the Distribution row and all its Includes rows are
    # saved together, or none are. For each Includes row the triggers check
    # the stock and the food bank (trg_IncludesCheckStock) and take the units
    # off the shelf (trg_IncludesTakeStock). If any item is refused, the whole
    # distribution is rolled back and no stock moves.
    with db.transaction(conn):
        cur = conn.execute(
            "INSERT INTO Distribution (bank_id, recipient_id, distribution_date, "
            "method, status) VALUES (?, ?, ?, ?, 'Scheduled')",
            (bank_id, recipient_id, distribution_date, method),
        )
        distribution_id = cur.lastrowid
        for inv_id, qty in items:
            conn.execute(
                "INSERT INTO Includes (distribution_id, inventory_id, quantity) "
                "VALUES (?, ?, ?)",
                (distribution_id, inv_id, qty),
            )

    # What was booked out, and what is left on the shelf after the triggers ran.
    columns, rows = db.query(
        conn,
        """
        SELECT ID.food_item, ID.category,
               X.quantity || ' ' || ID.unit AS handed_out,
               ID.quantity || ' ' || ID.unit AS left_on_shelf,
               ID.storage_location
        FROM Includes X
        JOIN InventoryDetails ID ON X.inventory_id = ID.inventory_id
        WHERE X.distribution_id = ?
        ORDER BY ID.food_item
        """,
        (distribution_id,),
    )
    _, summary = db.query(
        conn,
        "SELECT recipient, food_bank, total_units FROM DistributionSummary "
        "WHERE distribution_id = ?",
        (distribution_id,),
    )
    recipient, food_bank, units = summary[0]
    return Result(
        message=f"Distribution {distribution_id} is scheduled: {units} units from "
                f"{food_bank} to {recipient} on {distribution_date} ({method}). "
                f"The units are off the shelf.",
        columns=columns, rows=rows,
        next_label="Assign a volunteer",
        next_url=url_for("emeka.option_7", distribution_id=distribution_id),
    )


register(
    bp, 6, SECTION, "Schedule a distribution",
    sql_type="INSERT × 2 tables · triggers · one transaction",
    description="Book food out to a household: which food bank, who gets it, "
                "when and how, and what comes off the shelf. Asking for more "
                "than the shelf holds, or for another food bank's food, is "
                "refused and nothing is saved.",
    fields=schedule_fields, run=schedule_distribution, owner=OWNER,
    action="Schedule the distribution",
)


# ---------------------------------------------------------------------------
# 7. Assign a volunteer to a distribution
# ---------------------------------------------------------------------------
ROLES = ["Driver", "Coordinator", "Loader"]
MAX_HOURS = 12  # one shift


def assign_fields(conn):
    """Form for option 7: a scheduled distribution, a volunteer, a role, and hours."""
    scheduled = choices(
        conn,
        """
        SELECT distribution_id,
               'Distribution ' || distribution_id || ': ' || food_bank || ' to '
               || recipient || ', ' || distribution_date || ' (' || method || '), '
               || volunteers || ' volunteer' || CASE volunteers WHEN 1 THEN '' ELSE 's' END
        FROM DistributionSummary
        WHERE status = 'Scheduled'
        ORDER BY distribution_date, distribution_id
        """,
    )
    volunteers = choices(
        conn,
        "SELECT volunteer_id, name || ' (' || COALESCE(availability, 'no availability given') || ')' "
        "FROM Volunteer ORDER BY name",
    )
    return [
        Field("distribution_id", "Scheduled distribution", "select", choices=scheduled,
              blank_label="Choose..." if scheduled else "No distributions are scheduled"),
        Field("volunteer_id", "Volunteer", "select", choices=volunteers),
        Field("role", "Role", "select", choices=[(r, r) for r in ROLES]),
        Field("hours", "Hours", "float", minimum=0.5, default=3,
              help=f"Up to {MAX_HOURS} hours, in half hours if needed."),
    ]


def assign_volunteer(conn, distribution_id, volunteer_id, role, hours):
    """Option 7: insert a Staffs row putting a volunteer on a scheduled distribution.

    Raises UserError for a bad role, too many hours, a distribution that is no
    longer scheduled, or a volunteer who is already on it.
    """
    if role not in ROLES:
        raise UserError("Choose Driver, Coordinator or Loader.")
    if hours > MAX_HOURS:
        raise UserError(f"One shift is at most {MAX_HOURS} hours.")

    # Only a distribution that is still Scheduled can get more volunteers;
    # it may have been completed or cancelled since the page was opened.
    _, rows = db.query(
        conn,
        "SELECT status FROM Distribution WHERE distribution_id = ?",
        (distribution_id,),
    )
    if not rows or rows[0]["status"] != "Scheduled":
        raise UserError(f"Distribution {distribution_id} is no longer scheduled.")

    # Staffs has the primary key (volunteer_id, distribution_id), so the same
    # volunteer can't be put on the same distribution twice.
    try:
        with db.transaction(conn):
            conn.execute(
                "INSERT INTO Staffs (volunteer_id, distribution_id, role, hours) "
                "VALUES (?, ?, ?, ?)",
                (volunteer_id, distribution_id, role, hours),
            )
    except sqlite3.IntegrityError:
        raise UserError("That volunteer is already on this distribution.")

    # Everyone now working this distribution.
    columns, rows = db.query(
        conn,
        """
        SELECT V.name AS volunteer, S.role, S.hours, V.phone
        FROM Staffs S
        JOIN Volunteer V ON S.volunteer_id = V.volunteer_id
        WHERE S.distribution_id = ?
        ORDER BY S.role, V.name
        """,
        (distribution_id,),
    )
    _, who = db.query(conn, "SELECT name FROM Volunteer WHERE volunteer_id = ?",
                      (volunteer_id,))
    name = who[0]["name"]
    return Result(
        message=f"{name} is on distribution {distribution_id} as {role.lower()} "
                f"for {hours:g} hours. It now has {len(rows)} "
                f"volunteer{'s' if len(rows) != 1 else ''}.",
        columns=columns, rows=rows,
        next_label="Complete or cancel it",
        next_url=url_for("emeka.option_8", distribution_id=distribution_id),
    )


register(
    bp, 7, SECTION, "Assign a volunteer",
    sql_type="INSERT · primary key check",
    description="Put a volunteer on a scheduled distribution as a driver, "
                "coordinator or loader, with the hours they'll work. The same "
                "person can't be added to the same distribution twice.",
    fields=assign_fields, run=assign_volunteer, owner=OWNER,
    action="Assign the volunteer",
)


# ---------------------------------------------------------------------------
# 8. Complete or cancel a distribution
# ---------------------------------------------------------------------------
ACTIONS = [
    ("complete", "Complete it: the food was picked up or delivered"),
    ("cancel", "Cancel it: delete it and put the food back on the shelf"),
]


def close_fields(conn):
    """Form for option 8: a scheduled distribution and whether to complete or cancel it."""
    scheduled = choices(
        conn,
        """
        SELECT distribution_id,
               'Distribution ' || distribution_id || ': ' || food_bank || ' to '
               || recipient || ', ' || distribution_date || ' (' || method || '), '
               || total_units || ' unit' || CASE total_units WHEN 1 THEN '' ELSE 's' END
        FROM DistributionSummary
        WHERE status = 'Scheduled'
        ORDER BY distribution_date, distribution_id
        """,
    )
    return [
        Field("distribution_id", "Scheduled distribution", "select", choices=scheduled,
              blank_label="Choose..." if scheduled else "No distributions are scheduled"),
        Field("action", "What happened", "select", choices=ACTIONS),
    ]


def close_distribution(conn, distribution_id, action):
    """Option 8: complete a scheduled distribution (UPDATE) or cancel it (DELETE).

    Cancelling deletes its Includes and Staffs rows and the distribution in one
    transaction; trg_IncludesReturnStock puts the units back on the shelf.
    """
    if action == "complete":
        # UPDATE: only a Scheduled distribution can be completed, so the
        # WHERE clause checks the status too. rowcount 0 means it wasn't.
        cur = db.execute(
            conn,
            "UPDATE Distribution SET status = 'Completed' "
            "WHERE distribution_id = ? AND status = 'Scheduled'",
            (distribution_id,),
        )
        if cur.rowcount == 0:
            raise UserError(f"Distribution {distribution_id} is no longer scheduled.")
        columns, rows = db.query(
            conn,
            "SELECT distribution_id, food_bank, recipient, distribution_date, method, "
            "status, total_units, volunteers FROM DistributionSummary "
            "WHERE distribution_id = ?",
            (distribution_id,),
        )
        return Result(
            message=f"Distribution {distribution_id} is completed. Its "
                    f"{rows[0]['total_units']} unit{'s' if rows[0]['total_units'] != 1 else ''} "
                    f"count as handed out.",
            columns=columns, rows=rows,
        )

    if action != "cancel":
        raise UserError("Choose complete or cancel.")

    # DELETE: one transaction removes the distribution and everything that
    # points at it. Deleting each Includes row fires trg_IncludesReturnStock,
    # which adds its units back to the shelf. If any step fails, nothing is
    # deleted and no stock moves.
    with db.transaction(conn):
        _, found = db.query(
            conn,
            "SELECT status FROM Distribution WHERE distribution_id = ?",
            (distribution_id,),
        )
        if not found or found[0]["status"] != "Scheduled":
            raise UserError(f"Distribution {distribution_id} is no longer scheduled.")
        # Remember what goes back on the shelf, to show it afterwards.
        _, returned = db.query(
            conn,
            "SELECT inventory_id, quantity FROM Includes WHERE distribution_id = ?",
            (distribution_id,),
        )
        conn.execute("DELETE FROM Includes WHERE distribution_id = ?", (distribution_id,))
        staff = conn.execute("DELETE FROM Staffs WHERE distribution_id = ?",
                             (distribution_id,)).rowcount
        conn.execute("DELETE FROM Distribution WHERE distribution_id = ?",
                     (distribution_id,))

    # The shelf after the trigger put the units back.
    columns, rows = [], []
    if returned:
        marks = ", ".join("?" * len(returned))
        back = {r["inventory_id"]: r["quantity"] for r in returned}
        _, shelf = db.query(
            conn,
            f"""
            SELECT inventory_id, food_item, quantity, unit, storage_location
            FROM InventoryDetails
            WHERE inventory_id IN ({marks})
            ORDER BY food_item
            """,
            tuple(back),
        )
        columns = ["food_item", "put_back", "now_on_shelf", "storage_location"]
        rows = [(r["food_item"], f"{back[r['inventory_id']]} {r['unit']}",
                 f"{r['quantity']} {r['unit']}", r["storage_location"]) for r in shelf]
    units = sum(r["quantity"] for r in returned)
    return Result(
        message=f"Distribution {distribution_id} is cancelled and deleted. "
                f"{units} unit{'s' if units != 1 else ''} went back on the shelf"
                + (f" and {staff} volunteer{'s were' if staff != 1 else ' was'} taken off it." if staff else "."),
        columns=columns, rows=rows,
        empty_message="It had no items, so nothing went back on the shelf.",
    )


register(
    bp, 8, SECTION, "Complete or cancel a distribution",
    sql_type="UPDATE / DELETE · trigger · transaction",
    description="Close out a scheduled distribution. Complete it once the food "
                "is picked up or delivered, or cancel it: it is deleted with "
                "its items and volunteers, and the food goes back on the shelf.",
    fields=close_fields, run=close_distribution, owner=OWNER,
    action="Close the distribution",
)


# ---------------------------------------------------------------------------
# 9. Volunteer hour rankings
# ---------------------------------------------------------------------------
def ranking_fields(conn):
    """Form for option 9: an optional food bank and a completed-only toggle."""
    return [
        Field("bank_id", "Food bank", "select", required=False,
              choices=bank_choices(conn), blank_label="All food banks"),
        Field("completed_only", "Only count completed distributions", "checkbox"),
    ]


def volunteer_rankings(conn, bank_id, completed_only):
    """Option 9: rank volunteers by total hours with a CTE and DENSE_RANK."""
    # The CTE (WITH ...) adds up each volunteer's shifts and hours first; the
    # main query then ranks those totals. DENSE_RANK gives volunteers with the
    # same hours the same rank, and the next rank follows on with no gap
    # (1, 2, 3, 3, 3, 4).
    # "? IS NULL OR ..." makes a filter optional: a blank food bank binds
    # NULL, so every bank matches.
    columns, rows = db.query(
        conn,
        """
        WITH VolunteerHours AS (
            SELECT S.volunteer_id,
                   COUNT(*)                     AS distributions,
                   SUM(S.hours)                 AS total_hours,
                   GROUP_CONCAT(DISTINCT S.role) AS roles
            FROM Staffs S
            JOIN Distribution D ON S.distribution_id = D.distribution_id
            WHERE (? IS NULL OR D.bank_id = ?)
              AND (? = 0 OR D.status = 'Completed')
            GROUP BY S.volunteer_id
        )
        SELECT DENSE_RANK() OVER (ORDER BY VH.total_hours DESC) AS rank,
               V.name AS volunteer,
               VH.total_hours AS hours,
               VH.distributions,
               REPLACE(VH.roles, ',', ', ') AS roles,
               V.availability
        FROM VolunteerHours VH
        JOIN Volunteer V ON VH.volunteer_id = V.volunteer_id
        ORDER BY rank, V.name
        """,
        (bank_id, bank_id, 1 if completed_only else 0),
    )
    message = None
    if rows:
        top = [r["volunteer"] for r in rows if r["rank"] == 1]
        total = sum(r["hours"] for r in rows)
        lead = top[0] if len(top) == 1 else ", ".join(top[:-1]) + " and " + top[-1]
        message = (f"{len(rows)} volunteer{'s' if len(rows) != 1 else ''} put in "
                   f"{total:g} hours. {lead} {'leads' if len(top) == 1 else 'share the lead'} "
                   f"with {rows[0]['hours']:g} hours.")
    return Result(message=message, columns=columns, rows=rows,
                  empty_message="No volunteer has worked a distribution here yet.")


register(
    bp, 9, SECTION, "Volunteer hour rankings",
    sql_type="SELECT · CTE + DENSE_RANK",
    description="Who has put in the most hours, at one food bank or across "
                "all of them. Volunteers with the same hours share a rank.",
    fields=ranking_fields, run=volunteer_rankings, owner=OWNER,
    action="Rank the volunteers",
)


# ---------------------------------------------------------------------------
# 10. Food bank distribution report
# ---------------------------------------------------------------------------
def report_fields(conn):
    """Form for option 10: optional start and end dates."""
    return [
        Field("start_date", "From", "date", required=False,
              help="Leave blank for no start date."),
        Field("end_date", "To", "date", required=False,
              help="Leave blank for no end date."),
    ]


def distribution_report(conn, start_date, end_date):
    """Option 10: one row per food bank summarizing its distributions in the date range.

    Raises UserError if the start date is after the end date.
    """
    if start_date and end_date and start_date > end_date:
        raise UserError("The start date is after the end date.")

    # One row per food bank, built on the DistributionSummary view (which
    # already joins Distribution, FoodBank and Recipient and totals each
    # distribution's units and volunteers). The LEFT JOIN keeps food banks
    # with no distributions in the window, so they show as 0 instead of
    # disappearing; the date filters sit in the ON clause for that reason.
    # COUNT, SUM and CASE turn the distributions into one line per bank.
    columns, rows = db.query(
        conn,
        """
        SELECT FB.name AS food_bank,
               COUNT(DS.distribution_id)                                  AS distributions,
               SUM(CASE WHEN DS.status = 'Completed' THEN 1 ELSE 0 END)   AS completed,
               SUM(CASE WHEN DS.status = 'Scheduled' THEN 1 ELSE 0 END)   AS scheduled,
               COUNT(DISTINCT DS.recipient_id)                            AS households,
               COALESCE(SUM(DS.total_units), 0)                           AS units,
               COALESCE(SUM(DS.volunteers), 0)                            AS volunteer_shifts
        FROM FoodBank FB
        LEFT JOIN DistributionSummary DS
               ON DS.bank_id = FB.bank_id
              AND (? IS NULL OR DS.distribution_date >= ?)
              AND (? IS NULL OR DS.distribution_date <= ?)
        GROUP BY FB.bank_id, FB.name
        ORDER BY units DESC, FB.name
        """,
        (start_date, start_date, end_date, end_date),
    )
    count = sum(r["distributions"] for r in rows)
    units = sum(r["units"] for r in rows)
    window = ""
    if start_date:
        window += f" from {start_date}"
    if end_date:
        window += f" to {end_date}"
    if count:
        message = (f"{count} distribution{'s' if count != 1 else ''} handed out "
                   f"{units} units{window}. {rows[0]['food_bank']} gave out the most.")
    else:
        message = f"No distributions{window}."
    return Result(message=message, columns=columns, rows=rows)


register(
    bp, 10, SECTION, "Food bank distribution report",
    sql_type="SELECT · view + LEFT JOIN + aggregate",
    description="Each food bank's distributions over a date range: how many, "
                "how many are completed or still scheduled, the households "
                "served, the units handed out and the volunteer shifts.",
    fields=report_fields, run=distribution_report, owner=OWNER,
    action="Show the report",
)
