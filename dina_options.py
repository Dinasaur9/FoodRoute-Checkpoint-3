"""
dina_options.py - Donation and inventory menu options (options 1-5).
Owner: Dina Seoudi

Each option is a `run(conn, **values)` function plus a `register(...)` call
that describes its form. The form values arrive already validated (see
web.py); the SQL binds every one of them with "?" placeholders.
All five options are built.
"""

from flask import Blueprint, url_for

import db
from web import Field, Result, UserError, bank_choices, choices, register

bp = Blueprint("dina", __name__)
SECTION = "Donations and inventory"
OWNER = "Dina"


# ---------------------------------------------------------------------------
# 1. Search a food bank's inventory
# ---------------------------------------------------------------------------
def search_inventory_fields(conn):
    """Form for option 1: a food bank, an optional category, and a zero-stock toggle."""
    categories = choices(
        conn, "SELECT DISTINCT category, category FROM FoodItem ORDER BY category"
    )
    return [
        Field("bank_id", "Food bank", "select", choices=bank_choices(conn)),
        Field("category", "Category", "select", required=False,
              choices=categories, blank_label="All categories"),
        Field("show_empty", "Include records with 0 units left", "checkbox"),
    ]


def search_inventory(conn, bank_id, category, show_empty):
    """Option 1: list one food bank's stock from the InventoryDetails view, soonest expiration first."""
    # "? IS NULL OR ..." makes the category filter optional.
    columns, rows = db.query(
        conn,
        """
        SELECT inventory_id AS id, food_item, category,
               quantity || ' ' || unit AS amount,
               expiration_date, days_left, label, storage_location
        FROM InventoryDetails
        WHERE bank_id = ?
          AND (? IS NULL OR category = ?)
          AND (? OR quantity > 0)
        ORDER BY expiration_date
        """,
        (bank_id, category, category, int(show_empty)),
    )
    return Result(columns=columns, rows=rows,
                  empty_message="No inventory matches those filters.")


register(
    bp, 1, SECTION, "Search a food bank's inventory",
    sql_type="SELECT · view (join)",
    description="Pick a food bank to list its shelves, soonest date first. "
                "Each row says whether it is good, inside its last 14 days, or expired.",
    fields=search_inventory_fields, run=search_inventory, owner=OWNER,
    action="Show the stock",
)


# ---------------------------------------------------------------------------
# 2. Items expiring within N days
# ---------------------------------------------------------------------------
def expiring_fields(conn):
    """Form for option 2: days to look ahead, an optional food bank, and an expired-food toggle."""
    return [
        Field("days", "Days ahead", "int", minimum=1, default=7,
              help="Food whose date falls between today and this many days from now."),
        Field("bank_id", "Food bank", "select", required=False,
              choices=bank_choices(conn), blank_label="All food banks"),
        Field("include_expired", "Also list food that has already expired", "checkbox"),
    ]


def expiring_items(conn, days, bank_id, include_expired):
    """Option 2: list in-stock food whose expiration date falls within the next `days` days."""
    # The cutoff date is built inside SQLite from the bound number of days:
    # date('now', 'localtime', '+7 days'). The number is never pasted into SQL.
    columns, rows = db.query(
        conn,
        """
        SELECT food_bank, food_item, category,
               quantity || ' ' || unit AS amount,
               expiration_date, days_left, label, storage_location
        FROM InventoryDetails
        WHERE quantity > 0
          AND expiration_date <= date('now', 'localtime', '+' || ? || ' days')
          AND (? OR expiration_date >= date('now', 'localtime'))
          AND (? IS NULL OR bank_id = ?)
        ORDER BY expiration_date, food_bank
        """,
        (days, int(include_expired), bank_id, bank_id),
    )
    message = None
    if rows:
        banks = len({r["food_bank"] for r in rows})
        message = (f"{len(rows)} item{'s' if len(rows) != 1 else ''} at "
                   f"{banks} food bank{'s' if banks != 1 else ''} should go out first.")
    return Result(message=message, columns=columns, rows=rows,
                  empty_message=f"Nothing runs out in the next {days} days.")


register(
    bp, 2, SECTION, "Items expiring within N days",
    sql_type="SELECT · view (join), date parameter",
    description="Choose how many days ahead to look. Everything that runs out "
                "of date in that window is listed, soonest first, so it goes "
                "out before it spoils.",
    fields=expiring_fields, run=expiring_items, owner=OWNER,
    action="Find expiring food",
)


# ---------------------------------------------------------------------------
# 3. Record a new donation
# ---------------------------------------------------------------------------
MAX_ITEMS = 4  # item rows on the form; a donation needs at least one


def record_donation_fields(conn):
    """Form for option 3: donor, food bank, date, and up to MAX_ITEMS item rows."""
    donors = choices(conn, "SELECT donor_id, name || ' (' || donor_type || ')' "
                           "FROM Donor ORDER BY name")
    items = choices(conn, "SELECT item_id, name || ', ' || unit FROM FoodItem ORDER BY name")
    fields = [
        Field("donor_id", "Donor", "select", choices=donors),
        Field("bank_id", "Food bank receiving it", "select", choices=bank_choices(conn)),
        Field("donation_date", "Date of the drop-off", "date", default="today"),
    ]
    for n in range(1, MAX_ITEMS + 1):
        first = n == 1
        fields += [
            Field(f"item{n}_id", "Food item", "select", required=first, choices=items,
                  group=f"Item {n}" + ("" if first else " (optional)")),
            Field(f"item{n}_qty", "Quantity", "int", required=first, minimum=1,
                  group=f"Item {n}" + ("" if first else " (optional)")),
            Field(f"item{n}_exp", "Expiration date", "date", required=first,
                  group=f"Item {n}" + ("" if first else " (optional)")),
        ]
    return fields


def record_donation(conn, donor_id, bank_id, donation_date, **item_values):
    """Option 3: insert a pending Donation and its DonationItem rows in one transaction.

    Raises UserError if an item row is half filled in or an item is listed twice.
    """
    # Collect the item rows the user filled in, and check each is complete.
    items = []
    for n in range(1, MAX_ITEMS + 1):
        row = (item_values[f"item{n}_id"], item_values[f"item{n}_qty"],
               item_values[f"item{n}_exp"])
        if all(v is None for v in row):
            continue
        if any(v is None for v in row):
            raise UserError(f"Item {n} needs a food item, a quantity and an expiration date.")
        items.append(row)
    item_ids = [i[0] for i in items]
    if len(item_ids) != len(set(item_ids)):
        raise UserError("The same food item is listed twice. Put the total on one row.")

    # One transaction: the Donation row and all its DonationItem rows are
    # saved together, or none of them are.
    with db.transaction(conn):
        cur = conn.execute(
            "INSERT INTO Donation (donor_id, bank_id, donation_date, status) "
            "VALUES (?, ?, ?, 'Pending')",
            (donor_id, bank_id, donation_date),
        )
        donation_id = cur.lastrowid
        for item_id, qty, exp in items:
            conn.execute(
                "INSERT INTO DonationItem (donation_id, item_id, quantity, expiration_date) "
                "VALUES (?, ?, ?, ?)",
                (donation_id, item_id, qty, exp),
            )

    columns, rows = db.query(
        conn,
        """
        SELECT FI.name AS food_item, FI.category,
               DI.quantity || ' ' || FI.unit AS amount, DI.expiration_date
        FROM DonationItem DI
        JOIN FoodItem FI ON DI.item_id = FI.item_id
        WHERE DI.donation_id = ?
        ORDER BY DI.expiration_date
        """,
        (donation_id,),
    )
    return Result(
        message=f"Donation {donation_id} is recorded as pending, with "
                f"{len(rows)} item{'s' if len(rows) != 1 else ''}. Its items go on "
                f"the shelf once it is marked received.",
        columns=columns, rows=rows,
        next_label="Mark it received",
        next_url=url_for("dina.option_4", donation_id=donation_id),
    )


register(
    bp, 3, SECTION, "Record a new donation",
    sql_type="INSERT × 2 tables · one transaction",
    description="Log a drop-off: who gave it, which food bank took it, and "
                "each item with its quantity and date. The donation and its "
                "items are saved together or not at all.",
    fields=record_donation_fields, run=record_donation, owner=OWNER,
    action="Record the donation",
)


# ---------------------------------------------------------------------------
# 4. Mark a donation as received
# ---------------------------------------------------------------------------
def receive_donation_fields(conn):
    """Form for option 4: a dropdown of the donations that are still pending."""
    pending = choices(
        conn,
        """
        SELECT D.donation_id,
               'Donation ' || D.donation_id || ': ' || DR.name || ' to ' || FB.name
               || ', ' || D.donation_date
        FROM Donation D
        JOIN Donor DR    ON D.donor_id = DR.donor_id
        JOIN FoodBank FB ON D.bank_id  = FB.bank_id
        WHERE D.status = 'Pending'
        ORDER BY D.donation_date
        """,
    )
    return [Field("donation_id", "Pending donation", "select", choices=pending,
                  blank_label="Choose..." if pending else "No donations are pending")]


def receive_donation(conn, donation_id):
    """Option 4: mark a pending donation received, then show the Inventory rows trg_DonationReceived added.

    Raises UserError if the donation is no longer pending.
    """
    _, before = db.query(conn, "SELECT COALESCE(MAX(inventory_id), 0) FROM Inventory")

    # The UPDATE fires trg_DonationReceived, which inserts one Inventory row
    # per item in the donation. "AND status = 'Pending'" makes sure a donation
    # is only ever received once.
    cur = db.execute(
        conn,
        "UPDATE Donation SET status = 'Received' "
        "WHERE donation_id = ? AND status = 'Pending'",
        (donation_id,),
    )
    if cur.rowcount == 0:
        raise UserError("That donation is no longer pending.")

    columns, rows = db.query(
        conn,
        """
        SELECT inventory_id AS id, food_bank, food_item,
               quantity || ' ' || unit AS amount,
               expiration_date, label, storage_location
        FROM InventoryDetails
        WHERE inventory_id > ?
        ORDER BY inventory_id
        """,
        (before[0][0],),
    )
    return Result(
        message=f"Donation {donation_id} is received. The trigger put "
                f"{len(rows)} item{'s' if len(rows) != 1 else ''} on the shelf "
                f"in the Receiving Area.",
        columns=columns, rows=rows,
        empty_message="The donation had no items, so nothing was shelved.",
    )


register(
    bp, 4, SECTION, "Mark a donation as received",
    sql_type="UPDATE · fires trg_DonationReceived",
    description="Check in a donation that is still pending. Marking it "
                "received makes the database copy every item onto the food "
                "bank's shelves, shown below.",
    fields=receive_donation_fields, run=receive_donation, owner=OWNER,
    action="Mark as received",
)


# ---------------------------------------------------------------------------
# 5. Donor history and totals
# ---------------------------------------------------------------------------
def donor_history_fields(conn):
    """Form for option 5: an optional donor and an optional kind of donor."""
    donors = choices(conn, "SELECT donor_id, name FROM Donor ORDER BY name")
    types = choices(conn, "SELECT DISTINCT donor_type, donor_type FROM Donor ORDER BY 1")
    return [
        Field("donor_id", "Donor", "select", required=False, choices=donors,
              blank_label="All donors, ranked"),
        Field("donor_type", "Kind of donor", "select", required=False, choices=types,
              blank_label="Every kind", help="Only used for the ranking of all donors."),
    ]


def donor_history(conn, donor_id, donor_type):
    """Option 5: one donor's donations, or, if no donor is picked, every donor ranked by units given."""
    if donor_id is not None:
        # One donor: each donation with its item count and units (GROUP BY donation).
        columns, rows = db.query(
            conn,
            """
            SELECT D.donation_id AS donation, D.donation_date AS date,
                   FB.name AS food_bank, D.status,
                   COUNT(DI.item_id) AS items,
                   COALESCE(SUM(DI.quantity), 0) AS units
            FROM Donation D
            JOIN FoodBank FB ON D.bank_id = FB.bank_id
            LEFT JOIN DonationItem DI ON DI.donation_id = D.donation_id
            WHERE D.donor_id = ?
            GROUP BY D.donation_id
            ORDER BY D.donation_date DESC
            """,
            (donor_id,),
        )
        _, who = db.query(conn, "SELECT name FROM Donor WHERE donor_id = ?", (donor_id,))
        units = sum(r["units"] for r in rows)
        return Result(
            message=f"{who[0][0]} has made {len(rows)} donation"
                    f"{'s' if len(rows) != 1 else ''}, {units:,} units in all.",
            columns=columns, rows=rows,
            empty_message="This donor has not made a donation yet.",
        )

    # All donors: totals per donor (GROUP BY donor), rejected donations left out.
    columns, rows = db.query(
        conn,
        """
        SELECT DR.name AS donor, DR.donor_type AS kind,
               COUNT(DISTINCT D.donation_id) AS donations,
               COALESCE(SUM(DI.quantity), 0) AS units,
               MAX(D.donation_date) AS last_donation
        FROM Donor DR
        LEFT JOIN Donation D
               ON D.donor_id = DR.donor_id AND D.status <> 'Rejected'
        LEFT JOIN DonationItem DI ON DI.donation_id = D.donation_id
        WHERE (? IS NULL OR DR.donor_type = ?)
        GROUP BY DR.donor_id
        ORDER BY units DESC, DR.name
        """,
        (donor_type, donor_type),
    )
    return Result(columns=columns, rows=rows, empty_message="No donors of that kind.")


register(
    bp, 5, SECTION, "Donor history and totals",
    sql_type="SELECT · joins + GROUP BY aggregate",
    description="Pick a donor to see every donation they made, or leave it "
                "blank to rank all donors by the units they have given.",
    fields=donor_history_fields, run=donor_history, owner=OWNER,
    action="Show donors",
)
