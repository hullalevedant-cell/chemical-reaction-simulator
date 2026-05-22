from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime

from utils.balancer import balance_equation


DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database.db")
JSON_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "reactions.json")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_column(cursor: sqlite3.Cursor, column_name: str, column_type: str, default_value: str) -> None:
    cursor.execute("PRAGMA table_info(reactions)")
    columns = {row[1] for row in cursor.fetchall()}
    if column_name not in columns:
        cursor.execute(
            f"ALTER TABLE reactions ADD COLUMN {column_name} {column_type} DEFAULT '{default_value}'"
        )


def init_db() -> None:
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS reactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reactants TEXT NOT NULL,
            products TEXT NOT NULL,
            balanced_equation TEXT NOT NULL,
            reaction_type TEXT NOT NULL,
            energy_type TEXT NOT NULL,
            description TEXT,
            class_level TEXT DEFAULT 'General',
            created_by TEXT DEFAULT 'user',
            created_at TEXT NOT NULL
        )
        """
    )

    # Migration safety for already-created databases.
    _ensure_column(cursor, "class_level", "TEXT", "General")
    _ensure_column(cursor, "created_by", "TEXT", "user")

    conn.commit()
    conn.close()


def normalize_species_text(species_text: str) -> str:
    parts = [p.strip() for p in species_text.split('+') if p.strip()]
    return " + ".join(sorted(parts))


def reaction_exists(reactants: str, products: str) -> bool:
    conn = get_connection()
    cursor = conn.cursor()

    normalized_reactants = normalize_species_text(reactants)
    normalized_products = normalize_species_text(products)

    cursor.execute(
        """
        SELECT 1
        FROM reactions
        WHERE REPLACE(reactants, ' ', '') = REPLACE(?, ' ', '')
          AND REPLACE(products, ' ', '') = REPLACE(?, ' ', '')
        LIMIT 1
        """,
        (normalized_reactants, normalized_products),
    )

    exists = cursor.fetchone() is not None
    conn.close()
    return exists


def add_reaction(
    reactants: str,
    products: str,
    reaction_type: str,
    energy_type: str,
    description: str,
    class_level: str = "General",
    created_by: str = "user",
) -> tuple[bool, str]:
    reactants = normalize_species_text(reactants)
    products = normalize_species_text(products)

    if reaction_exists(reactants, products):
        return False, "This reaction already exists in the database."

    try:
        balanced = balance_equation(reactants, products)
    except Exception as exc:
        return False, f"Could not balance equation: {exc}"

    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        INSERT INTO reactions
        (reactants, products, balanced_equation, reaction_type, energy_type, description, class_level, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            reactants,
            products,
            balanced,
            reaction_type.strip(),
            energy_type.strip(),
            description.strip(),
            class_level.strip() or "General",
            created_by,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )

    conn.commit()
    conn.close()
    return True, "Reaction saved successfully."


def get_all_reactions() -> list[sqlite3.Row]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM reactions ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_reaction_choices() -> list[sqlite3.Row]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT id, reactants, products, class_level
        FROM reactions
        ORDER BY
            CASE class_level
                WHEN 'Class 9' THEN 1
                WHEN 'Class 10' THEN 2
                WHEN 'Class 11' THEN 3
                WHEN 'Class 12' THEN 4
                ELSE 5
            END,
            reactants ASC
        """
    )
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_common_species(limit: int = 80) -> list[str]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT reactants, products FROM reactions")
    rows = cursor.fetchall()
    conn.close()

    species: set[str] = set()
    for row in rows:
        reactants = row["reactants"] if isinstance(row, sqlite3.Row) else row[0]
        products = row["products"] if isinstance(row, sqlite3.Row) else row[1]
        for chunk in (reactants, products):
            for item in chunk.split("+"):
                clean = item.strip()
                if clean:
                    species.add(clean)

    return sorted(species)[:limit]


def search_reactions(query: str = "", reaction_type: str = "", class_level: str = "") -> list[sqlite3.Row]:
    conn = get_connection()
    cursor = conn.cursor()

    sql = "SELECT * FROM reactions WHERE 1=1"
    params: list[str] = []

    if query.strip():
        sql += " AND (reactants LIKE ? OR products LIKE ? OR description LIKE ?)"
        like_query = f"%{query.strip()}%"
        params.extend([like_query, like_query, like_query])

    if reaction_type.strip():
        sql += " AND reaction_type LIKE ?"
        params.append(f"%{reaction_type.strip()}%")

    if class_level.strip():
        sql += " AND class_level = ?"
        params.append(class_level.strip())

    sql += " ORDER BY id DESC"

    cursor.execute(sql, params)
    rows = cursor.fetchall()
    conn.close()
    return rows


def find_reaction_by_reactants(reactants: str) -> sqlite3.Row | None:
    conn = get_connection()
    cursor = conn.cursor()

    normalized = normalize_species_text(reactants)
    cursor.execute(
        """
        SELECT * FROM reactions
        WHERE REPLACE(reactants, ' ', '') = REPLACE(?, ' ', '')
        LIMIT 1
        """,
        (normalized,),
    )

    row = cursor.fetchone()
    conn.close()
    return row


def find_reaction_by_id(reaction_id: int) -> sqlite3.Row | None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM reactions WHERE id = ?", (reaction_id,))
    row = cursor.fetchone()
    conn.close()
    return row


def get_counts_by_class() -> list[tuple[str, int]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT class_level, COUNT(*) AS total
        FROM reactions
        GROUP BY class_level
        ORDER BY total DESC
        """
    )
    rows = [(row[0] or "General", row[1]) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_counts_by_type() -> list[tuple[str, int]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT reaction_type, COUNT(*) AS total
        FROM reactions
        GROUP BY reaction_type
        ORDER BY total DESC
        LIMIT 8
        """
    )
    rows = [(row[0], row[1]) for row in cursor.fetchall()]
    conn.close()
    return rows


def get_daily_creation_stats(limit_days: int = 10) -> list[tuple[str, int]]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT substr(created_at, 1, 10) as day, COUNT(*) as total
        FROM reactions
        GROUP BY day
        ORDER BY day DESC
        LIMIT ?
        """,
        (limit_days,),
    )
    rows = list(reversed([(row[0], row[1]) for row in cursor.fetchall()]))
    conn.close()
    return rows


def seed_predefined_reactions() -> None:
    if not os.path.exists(JSON_PATH):
        return

    with open(JSON_PATH, "r", encoding="utf-8") as file:
        data = json.load(file)

    for reaction in data:
        success, _ = add_reaction(
            reactants=reaction["reactants"],
            products=reaction["products"],
            reaction_type=reaction.get("reaction_type", "Unknown"),
            energy_type=reaction.get("energy_type", "Unknown"),
            description=reaction.get("description", ""),
            class_level=reaction.get("class_level", "General"),
            created_by=reaction.get("created_by", "system"),
        )
        if not success:
            # Keep predefined records refreshed if they already exist.
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE reactions
                SET reaction_type = ?,
                    energy_type = ?,
                    description = ?,
                    class_level = ?,
                    created_by = ?
                WHERE REPLACE(reactants, ' ', '') = REPLACE(?, ' ', '')
                  AND REPLACE(products, ' ', '') = REPLACE(?, ' ', '')
                """,
                (
                    reaction.get("reaction_type", "Unknown"),
                    reaction.get("energy_type", "Unknown"),
                    reaction.get("description", ""),
                    reaction.get("class_level", "General"),
                    reaction.get("created_by", "system"),
                    normalize_species_text(reaction["reactants"]),
                    normalize_species_text(reaction["products"]),
                ),
            )
            conn.commit()
            conn.close()
