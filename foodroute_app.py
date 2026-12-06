"""
foodroute_app.py - FoodRoute interactive command-line application.

Run with:  python foodroute_app.py

Shows a numbered menu. Each option asks for its inputs, runs parameterized
SQL against Checkpoint3-dbase.sqlite3, and prints the results. No SQL is
typed by the user; it is all hidden behind the menu.
"""

import sqlite3

import db
import ui
import dina_options as dina
import emeka_options as emeka

# Menu number -> (section, label, function). Sections only group the display.
MENU = {
    "1":  ("Donations & Inventory", "Search a food bank's inventory",   dina.search_inventory),
    "2":  ("Donations & Inventory", "Items expiring within N days",     dina.expiring_items),
    "3":  ("Donations & Inventory", "Record a new donation",            dina.record_donation),
    "4":  ("Donations & Inventory", "Mark a donation as received",      dina.receive_donation),
    "5":  ("Donations & Inventory", "Donor history and totals",         dina.donor_history),
    "6":  ("Distributions & Volunteers", "Schedule a distribution",      emeka.schedule_distribution),
    "7":  ("Distributions & Volunteers", "Assign a volunteer",           emeka.assign_volunteer),
    "8":  ("Distributions & Volunteers", "Complete or cancel a distribution",
           emeka.complete_or_cancel_distribution),
    "9":  ("Distributions & Volunteers", "Volunteer hour rankings",      emeka.volunteer_rankings),
    "10": ("Distributions & Volunteers", "Food bank distribution report", emeka.food_bank_report),
}


def show_menu():
    """Print the main menu, grouped by section."""
    print("\n================ FoodRoute ================")
    section = None
    for key, (sec, label, _) in MENU.items():
        if sec != section:
            section = sec
            print(f"\n {section}")
        print(f"  {key:>2}. {label}")
    print("\n   0. Exit")
    print("  (type q at any prompt to go back)")


def main():
    """Main loop: show the menu, run the chosen option, repeat."""
    conn = db.connect()
    try:
        while True:
            show_menu()
            choice = input("\nChoose an option: ").strip()
            if choice in ("0", "q"):
                print("Goodbye.")
                break
            if choice not in MENU:
                print("  Please choose one of the numbers shown.")
                continue
            _, label, action = MENU[choice]
            print(f"\n--- {label} ---")
            try:
                action(conn)
            except ui.Cancelled:
                print("  Cancelled.")
            except sqlite3.Error as err:
                # Constraint, foreign key and trigger errors land here after
                # db.transaction() has already rolled the change back.
                print(f"  The database refused that change: {err}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
