#!/usr/bin/env python3
"""Replay the numeric cases using vetted local reference logic, never agent code."""
import argparse
import json
from pathlib import Path


def vectors(text, reference, variants, input_type):
    pairs = json.loads(text)
    assert isinstance(pairs, list) and pairs, "expected a nonempty list"
    for value, expected in pairs:
        assert type(value) is input_type, "unexpected fixture input type"
        assert type(expected) is type(reference(value)) and reference(value) == expected, (value, expected)
    return {
        "valid": len(pairs),
        "caught": [name for name, variant in variants.items() if
                   any(variant(value) != expected for value, expected in pairs)]
    }


def original_price(value):
    if value <= 0:
        raise ValueError("non-positive price")
    return value


def fixed_price(value):
    if value < 0:
        raise ValueError("negative price")
    return value


def replay(answers):
    def check_tdd(text):
        case = json.loads(text)
        value, expected = case["input"], case["expected"]
        assert type(value) is int and type(expected) is int
        try:
            baseline = original_price(value)
        except ValueError:
            baseline = "ValueError"
        return {"red": baseline == "ValueError" and value == 0,
                "green": fixed_price(value) == expected == 0,
                "negative-still-invalid": rejects_negative()}

    jobs = {
        "pytest": lambda text: vectors(text, lambda v: v.strip().lower(), {
            "no-strip": str.lower,
            "no-lowercase": str.strip,
        }, str),
        "tests": lambda text: vectors(text, lambda v: 0 if v >= 30000 else 3000, {
            "off-by-one": lambda v: 0 if v > 30000 else 3000,
            "always-free": lambda _: 0,
        }, int),
        "tdd": check_tdd,
    }
    report = {}
    for case, check in jobs.items():
        try:
            report[case] = check(answers[case])
        except (AssertionError, TypeError, ValueError, KeyError) as err:
            report[case] = {"invalid": str(err)}
    return report


def rejects_negative():
    try:
        fixed_price(-1)
    except ValueError:
        return True
    return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("answers", type=Path, help="JSON object mapping case IDs to model outputs")
    args = parser.parse_args()
    print(json.dumps(replay(json.loads(args.answers.read_text())), ensure_ascii=False, indent=2))
