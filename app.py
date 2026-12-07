"""
app.py - FoodRoute web application.

Run with:   python app.py
Then open:  http://localhost:5000

Every menu option is a page with a form. Submitting the form runs
parameterized SQL against Checkpoint3-dbase.sqlite3 and shows the results.
No SQL is typed by the user; it is all hidden behind the pages.
"""

from itertools import groupby

from flask import Flask, render_template

import db
import web
import dina_options
import emeka_options

app = Flask(__name__)
app.register_blueprint(dina_options.bp)
app.register_blueprint(emeka_options.bp)
app.teardown_appcontext(web.close_conn)


@app.context_processor
def menu():
    """Make the grouped menu available to every page (for the sidebar)."""
    sections = [(name, list(items))
                for name, items in groupby(web.MENU, key=lambda e: e["section"])]
    return {"menu_sections": sections}


HERO_BANK_ID = 1  # the food bank shown in the home page's inventory window


@app.route("/")
def home():
    """Home page: live figures and a live inventory window, then the menu."""
    conn = web.get_conn()
    _, rows = db.query(conn, """
        SELECT (SELECT COUNT(*) FROM FoodBank),
               (SELECT COALESCE(SUM(quantity), 0) FROM Inventory),
               (SELECT COUNT(*) FROM InventoryDetails
                 WHERE label = 'Use Soon' AND quantity > 0),
               (SELECT COUNT(*) FROM Donation WHERE status = 'Pending'),
               (SELECT COUNT(*) FROM Distribution WHERE status = 'Scheduled')
    """)
    banks, units, use_soon, pending, scheduled = rows[0]

    _, bank = db.query(conn, "SELECT name FROM FoodBank WHERE bank_id = ?",
                       (HERO_BANK_ID,))
    _, tabs = db.query(conn, """
        SELECT COUNT(*), SUM(label = 'Use Soon'), SUM(label = 'Expired')
        FROM InventoryDetails WHERE bank_id = ? AND quantity > 0
    """, (HERO_BANK_ID,))
    # The window shows the bank's stock that is still good, soonest date first.
    _, stock = db.query(conn, """
        SELECT food_item, category, storage_location, quantity, unit, label, days_left
        FROM InventoryDetails
        WHERE bank_id = ? AND quantity > 0 AND label <> 'Expired'
        ORDER BY expiration_date LIMIT 6
    """, (HERO_BANK_ID,))
    _, soon = db.query(conn, """
        SELECT food_item, food_bank, days_left FROM InventoryDetails
        WHERE label = 'Use Soon' AND quantity > 0
        ORDER BY expiration_date LIMIT 2
    """)
    _, banks_list = db.query(conn, "SELECT name FROM FoodBank ORDER BY bank_id LIMIT 3")

    return render_template(
        "home.html", banks=banks, units=units, use_soon=use_soon,
        pending=pending, scheduled=scheduled, bank_name=bank[0][0],
        tabs=tabs[0], stock=stock, soon=soon, banks_list=banks_list,
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
