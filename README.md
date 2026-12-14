# FoodRoute: Community Food Donation and Distribution Database

CSE 111 Fall 2026, Project Checkpoint 3. Team: Emeka Sha and Dina Seoudi.

FoodRoute tracks food from the donor to the household. Food banks record
incoming donations, put the donated food on their shelves, see what is about
to expire, schedule distributions to households, staff them with volunteers,
and report on what they handed out.

The application is a Python Flask web app on top of a SQLite database. Every
database operation sits behind a page with a form, so the user never types SQL.

## How to run it

You need Python 3.9 or newer.

```
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000 in a browser. The sidebar lists the ten menu
options. Each page shows a form, the results, and the SQL that ran, with the
values that were bound to its `?` placeholders.

The app reads and writes `Checkpoint3-dbase.sqlite3` in this folder. To try
changes without touching it, make a copy first and restore it afterwards.

## Files

| File | What it is |
|---|---|
| `app.py` | Starts the Flask app, builds the sidebar menu and the home page. |
| `db.py` | Database layer: opens the connection with foreign keys on, runs parameterized queries, and groups writes into transactions that commit or roll back together. |
| `web.py` | Shared form code: field definitions, server-side input validation, and `register()`, which turns each menu option into a page. |
| `dina_options.py` | Menu options 1-5: inventory and donations (Dina Seoudi). |
| `emeka_options.py` | Menu options 6-10: distributions and volunteers (Emeka Sha). |
| `templates/`, `static/` | HTML templates, CSS and JavaScript for the pages. |
| `Checkpoint3-dbase.sqlite3` | The populated SQLite database. |
| `Checkpoint3-script.sql` | The full SQL script: the 30 Checkpoint 2 statements with updated views and trigger, plus 3 new triggers. Changes are listed at the top. Some statements change data, so run it on a copy of the database. |
| `Checkpoint3-slides.pptx` | Presentation slides. |
| `Checkpoint3-specs.pdf` | Project design and specification. |
| `Checkpoint3-contributions.pdf` | Contribution breakdown for each team member. |

## Database

- **11 tables:** Donor, FoodBank, FoodItem, Recipient, Volunteer, Donation,
  DonationItem, Inventory, Distribution, Includes, Staffs.
- **2 views:** `InventoryDetails` (stock with days left and an OK / Use Soon /
  Expired label) and `DistributionSummary` (each distribution with its total
  units and volunteer count).
- **4 triggers:** `trg_DonationReceived` puts a donation's items on the shelf
  when it is marked received; `trg_IncludesCheckStock`,
  `trg_IncludesTakeStock` and `trg_IncludesReturnStock` check, deduct and
  restore stock as distributions are scheduled or cancelled.
- **9 indexes** on the foreign keys and expiration dates used for lookups.

## Menu options

| # | Option | SQL |
|---|---|---|
| 1 | Search a food bank's inventory | SELECT on a view |
| 2 | Items expiring within N days | SELECT with a date parameter |
| 3 | Record a new donation | INSERT into 2 tables, one transaction |
| 4 | Mark a donation as received | UPDATE that fires a trigger |
| 5 | Donor history and totals | SELECT with joins and GROUP BY |
| 6 | Schedule a distribution | INSERT into 2 tables, triggers, one transaction |
| 7 | Assign a volunteer | INSERT with a primary key check |
| 8 | Complete or cancel a distribution | UPDATE or DELETE, trigger, transaction |
| 9 | Volunteer hour rankings | SELECT with a CTE and DENSE_RANK |
| 10 | Food bank distribution report | SELECT on a view with LEFT JOIN and aggregates |

## How user input is kept safe

- Input is checked on the server before any SQL runs: numbers must be
  numbers, dates must be real dates, and a dropdown value must be one of the
  choices offered.
- User values are never pasted into SQL text. Every statement uses `?`
  placeholders and the values are bound separately by `sqlite3`, which
  prevents SQL injection.
- Foreign keys are enforced on every connection, and multi-step changes run
  in one transaction, so a refused step (for example asking for more food
  than is on the shelf) rolls back the whole change.
