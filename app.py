from __future__ import annotations

from collections import deque
from math import exp

from flask import Flask, flash, redirect, render_template, request, url_for

from utils.balancer import balance_equation
from utils.database import (
    add_reaction,
    find_reaction_by_id,
    get_all_reactions,
    get_common_species,
    get_counts_by_class,
    get_counts_by_type,
    get_daily_creation_stats,
    get_reaction_choices,
    init_db,
    search_reactions,
    seed_predefined_reactions,
)
from utils.reaction_engine import simulate_reaction


app = Flask(__name__)
app.secret_key = "chemistry_project_secret_key"
recent_history: deque[str] = deque(maxlen=8)


def setup() -> None:
    init_db()
    seed_predefined_reactions()


def _bar_data(rows: list[tuple[str, int]]) -> list[dict]:
    if not rows:
        return []
    max_value = max(value for _, value in rows) or 1
    return [
        {
            "label": label,
            "value": value,
            "percentage": round((value / max_value) * 100, 2),
        }
        for label, value in rows
    ]


def _line_points(rows: list[tuple[str, int]], width: int = 640, height: int = 220) -> str:
    if not rows:
        return ""
    max_value = max(v for _, v in rows) or 1
    step_x = width / max(1, len(rows) - 1)
    points: list[str] = []
    for idx, (_, value) in enumerate(rows):
        x = idx * step_x
        y = height - (value / max_value) * (height - 20)
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


def _parse_coefficient_species(side: str) -> list[tuple[int, str]]:
    parsed: list[tuple[int, str]] = []
    for term in side.split("+"):
        piece = term.strip()
        idx = 0
        while idx < len(piece) and piece[idx].isdigit():
            idx += 1
        coeff = int(piece[:idx]) if idx > 0 else 1
        species = piece[idx:].strip()
        if species:
            parsed.append((coeff, species))
    return parsed


def _polyline_from_values(values: list[float], width: int = 640, height: int = 220) -> str:
    if not values:
        return ""
    max_value = max(values) or 1.0
    step_x = width / max(1, len(values) - 1)
    points = []
    for idx, value in enumerate(values):
        x = idx * step_x
        y = height - (value / max_value) * (height - 20)
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


def _build_kinetics_graphs(balanced_equation: str) -> dict:
    left, right = [part.strip() for part in balanced_equation.split("->", 1)]
    reactants = _parse_coefficient_species(left)
    products = _parse_coefficient_species(right)
    times = list(range(0, 11))
    rate_constant = 0.35

    concentration_lines: list[dict] = []
    palette = ["#0f766e", "#0369a1", "#be123c", "#ea580c", "#7c3aed", "#1d4ed8"]

    for idx, (coeff, species) in enumerate(reactants):
        values = [round(coeff * exp(-rate_constant * t), 4) for t in times]
        concentration_lines.append(
            {
                "name": f"{species} (reactant)",
                "color": palette[idx % len(palette)],
                "values": values,
                "points": _polyline_from_values(values),
            }
        )

    for idx, (coeff, species) in enumerate(products):
        values = [round(coeff * (1 - exp(-rate_constant * t)), 4) for t in times]
        concentration_lines.append(
            {
                "name": f"{species} (product)",
                "color": palette[(idx + len(reactants)) % len(palette)],
                "values": values,
                "points": _polyline_from_values(values),
            }
        )

    rate_values = [round(rate_constant * exp(-rate_constant * t), 4) for t in times]
    conversion_values = [round((1 - exp(-rate_constant * t)) * 100, 2) for t in times]

    return {
        "time_labels": times,
        "concentration_lines": concentration_lines,
        "rate_values": rate_values,
        "rate_points": _polyline_from_values(rate_values),
        "conversion_values": conversion_values,
        "conversion_points": _polyline_from_values(conversion_values),
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/simulator")
def simulator():
    choices = get_reaction_choices()
    species_options = get_common_species()
    return render_template(
        "simulator.html",
        recent_history=list(recent_history),
        reaction_choices=choices,
        species_options=species_options,
    )


@app.route("/simulate", methods=["POST"])
def simulate():
    reactants = request.form.get("reactants", "").strip()
    selected_id = request.form.get("selected_reaction_id", "").strip()

    if selected_id and not reactants:
        selected = find_reaction_by_id(int(selected_id))
        if selected:
            reactants = selected["reactants"]

    if not reactants:
        flash("Enter reactants or select a predefined reaction.", "error")
        return redirect(url_for("simulator"))

    result = simulate_reaction(reactants)
    recent_history.appendleft(result["reactants"])
    graph_data = _build_kinetics_graphs(result["balanced_equation"]) if result.get("found") else None
    return render_template("result.html", result=result, graph_data=graph_data)


@app.route("/add-reaction")
def add_reaction_page():
    return render_template("add_reaction.html")


@app.route("/save-reaction", methods=["POST"])
def save_reaction():
    reactants = request.form.get("reactants", "").strip()
    products = request.form.get("products", "").strip()
    reaction_type = request.form.get("reaction_type", "").strip()
    energy_type = request.form.get("energy_type", "").strip()
    description = request.form.get("description", "").strip()
    class_level = request.form.get("class_level", "General").strip() or "General"
    created_by = request.form.get("created_by", "student").strip() or "student"

    if not all([reactants, products, reaction_type, energy_type, description]):
        flash("All fields are required to save a custom reaction.", "error")
        return redirect(url_for("add_reaction_page"))

    success, message = add_reaction(
        reactants=reactants,
        products=products,
        reaction_type=reaction_type,
        energy_type=energy_type,
        description=description,
        class_level=class_level,
        created_by=created_by,
    )

    flash(message, "success" if success else "error")
    return redirect(url_for("add_reaction_page"))


@app.route("/reactions")
def reactions():
    data = get_all_reactions()
    return render_template("reactions.html", reactions=data)


@app.route("/search")
def search():
    query = request.args.get("query", "").strip()
    reaction_type = request.args.get("reaction_type", "").strip()
    class_level = request.args.get("class_level", "").strip()
    results = search_reactions(query=query, reaction_type=reaction_type, class_level=class_level)
    return render_template(
        "reactions.html",
        reactions=results,
        query=query,
        reaction_type=reaction_type,
        class_level=class_level,
        search_mode=True,
    )


@app.route("/balance", methods=["POST"])
def balance_direct():
    reactants = request.form.get("balance_reactants", "").strip()
    products = request.form.get("balance_products", "").strip()

    if not reactants or not products:
        flash("Please enter both reactants and products to balance.", "error")
        return redirect(url_for("simulator"))

    try:
        balanced = balance_equation(reactants, products)
        flash(f"Balanced Equation: {balanced}", "success")
    except Exception as exc:
        flash(f"Unable to balance equation: {exc}", "error")

    return redirect(url_for("simulator"))


@app.route("/analytics")
def analytics():
    class_rows = get_counts_by_class()
    type_rows = get_counts_by_type()
    trend_rows = get_daily_creation_stats(limit_days=12)

    return render_template(
        "analytics.html",
        class_bars=_bar_data(class_rows),
        type_bars=_bar_data(type_rows),
        trend_rows=trend_rows,
        trend_points=_line_points(trend_rows),
    )


if __name__ == "__main__":
    setup()
    app.run(debug=True)
else:
    setup()
