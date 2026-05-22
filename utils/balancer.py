from __future__ import annotations

from functools import reduce
from math import gcd

from sympy import Matrix, lcm


def _parse_formula(formula: str) -> dict[str, int]:
    """Parse a chemical formula into element-count dictionary."""
    i = 0
    n = len(formula)

    def parse_group() -> dict[str, int]:
        nonlocal i
        counts: dict[str, int] = {}
        while i < n:
            if formula[i] == '(':
                i += 1
                inner = parse_group()
                multiplier = parse_number()
                for el, c in inner.items():
                    counts[el] = counts.get(el, 0) + c * multiplier
            elif formula[i] == ')':
                i += 1
                return counts
            elif formula[i].isalpha():
                element = formula[i]
                i += 1
                while i < n and formula[i].islower():
                    element += formula[i]
                    i += 1
                num = parse_number()
                counts[element] = counts.get(element, 0) + num
            else:
                # Skip unexpected characters safely.
                i += 1
        return counts

    def parse_number() -> int:
        nonlocal i
        start = i
        while i < n and formula[i].isdigit():
            i += 1
        return int(formula[start:i]) if start != i else 1

    return parse_group()


def _split_species(part: str) -> list[str]:
    return [s.strip() for s in part.split('+') if s.strip()]


def balance_equation(reactants: str, products: str) -> str:
    """
    Balance chemical equation using linear algebra with SymPy.
    Returns a string like '2H2 + O2 -> 2H2O'.
    """
    left = _split_species(reactants)
    right = _split_species(products)

    if not left or not right:
        raise ValueError("Both reactants and products are required.")

    species = left + right
    elements: list[str] = []
    species_maps: list[dict[str, int]] = []

    for formula in species:
        parsed = _parse_formula(formula)
        if not parsed:
            raise ValueError(f"Invalid chemical formula: {formula}")
        species_maps.append(parsed)
        for el in parsed.keys():
            if el not in elements:
                elements.append(el)

    matrix_rows = []
    for element in elements:
        row = []
        for idx, parsed in enumerate(species_maps):
            count = parsed.get(element, 0)
            if idx >= len(left):
                count *= -1
            row.append(count)
        matrix_rows.append(row)

    m = Matrix(matrix_rows)
    null_space = m.nullspace()

    if not null_space:
        raise ValueError("Unable to balance this equation.")

    vector = null_space[0]
    denominators = [term.q for term in vector]
    scale_factor = lcm(denominators)
    coeffs = [int(term * scale_factor) for term in vector]

    # Make all coefficients positive.
    if any(c < 0 for c in coeffs):
        coeffs = [-c for c in coeffs]

    # Reduce coefficients by gcd.
    divisor = reduce(gcd, [abs(c) for c in coeffs if c != 0], 1)
    coeffs = [c // divisor for c in coeffs]

    left_part = []
    right_part = []

    for c, s in zip(coeffs[: len(left)], left):
        left_part.append(f"{c if c != 1 else ''}{s}")
    for c, s in zip(coeffs[len(left) :], right):
        right_part.append(f"{c if c != 1 else ''}{s}")

    return f"{' + '.join(left_part)} -> {' + '.join(right_part)}"


def balance_from_equation_string(equation: str) -> str:
    """Helper for equations in format 'A + B -> C + D'."""
    if '->' not in equation:
        raise ValueError("Equation must include '->'.")
    reactants, products = equation.split('->', 1)
    return balance_equation(reactants.strip(), products.strip())
