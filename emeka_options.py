"""
emeka_options.py - Distribution and volunteer menu options (options 6-10).
Owner: Emeka Sha

Each option is a `run(conn, **values)` function plus a `register(...)` call
that describes its form. The form values arrive already validated (see
web.py); the SQL must bind every one of them with "?" placeholders.
See search_inventory in dina_options.py for a finished example.
"""

from flask import Blueprint

import db
from web import Field, Result, bank_choices, choices, register

bp = Blueprint("emeka", __name__)
SECTION = "Distributions and volunteers"
OWNER = "Emeka"


# ---------------------------------------------------------------------------
# 6-10. Not built yet. Replace run=None with a function and add fields.
# ---------------------------------------------------------------------------
register(
    bp, 6, SECTION, "Schedule a distribution",
    sql_type="INSERT · trigger · transaction",
    description="Inputs: food bank, recipient, date, method (Pickup / "
                "Delivery / Mobile Pantry) and the items (inventory record, "
                "quantity). INSERT into Distribution with status 'Scheduled', "
                "then INSERT into Includes per item, in one db.transaction(). "
                "trg_IncludesCheckStock refuses short stock or another bank's "
                "items; trg_IncludesTakeStock subtracts the units.",
    owner=OWNER,
)

register(
    bp, 7, SECTION, "Assign a volunteer",
    sql_type="INSERT",
    description="Inputs: a Scheduled distribution, volunteer, role (Driver / "
                "Coordinator / Loader) and hours. INSERT INTO Staffs.",
    owner=OWNER,
)

register(
    bp, 8, SECTION, "Complete or cancel a distribution",
    sql_type="UPDATE / DELETE · trigger",
    description="Inputs: a Scheduled distribution and an action. Complete: "
                "UPDATE Distribution SET status = 'Completed'. Cancel: DELETE "
                "its Includes rows (trg_IncludesReturnStock puts the units "
                "back), its Staffs rows, then the Distribution, in one "
                "db.transaction().",
    owner=OWNER,
)

register(
    bp, 9, SECTION, "Volunteer hour rankings",
    sql_type="SELECT · CTE + DENSE_RANK",
    description="Input: food bank (optional). CTE summing hours per volunteer "
                "from Staffs, ranked with DENSE_RANK().",
    owner=OWNER,
)

register(
    bp, 10, SECTION, "Food bank distribution report",
    sql_type="SELECT · view + aggregate",
    description="Inputs: start and end date. DistributionSummary view with "
                "COUNT and SUM(total_units), grouped by food bank and status.",
    owner=OWNER,
)
