# Chemical Reaction Simulator

Python + Flask based chemistry project focused on simulation logic, balancing, database handling, and custom reaction addition.

## New Upgrades

- Textbook-style reaction bank for Class 9, 10, 11, 12.
- Dropdown to select predefined reactions directly in simulator.
- Manual reactant simulation still supported.
- Custom reaction form with class-level tagging.
- Automatic equation balancing using SymPy.
- Search by text, reaction type, and class level.
- Analytics page with visual graphs:
  - Reactions by class
  - Top reaction types
  - Recent additions trend line graph
- Improved responsive and aesthetic UI.

## Stack

- Python
- Flask
- SQLite (`sqlite3`)
- SymPy
- HTML/CSS (minimal JS)
- JSON seed data

## Run Steps

```bash
cd chemical_reaction_simulator
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open: `http://127.0.0.1:5000`

## Main Routes

- `/` home
- `/simulator` simulation + equation balancer
- `/simulate` reaction execution
- `/add-reaction` add custom reaction form
- `/save-reaction` save into SQLite
- `/reactions` all reactions table
- `/search` filtered search
- `/analytics` graph dashboard

## Core Files

- `app.py` - Flask routes and app flow
- `utils/balancer.py` - equation balancing logic
- `utils/database.py` - SQLite operations + analytics queries
- `utils/reaction_engine.py` - reaction matching logic
- `reactions.json` - predefined textbook-level seed reactions

