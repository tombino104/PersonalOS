from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Item:
    weight: int | Fraction
    done: bool
    optional: bool = False


def share(weight: int, areas: int) -> int | Fraction:
    split = Fraction(weight, areas)
    return int(split) if split.denominator == 1 else split


def _plain(value: int | Fraction) -> int | float:
    return int(value) if value == int(value) else float(value)


def tally(items: Iterable[Item]) -> tuple[int | float, int | float]:
    maximum = 0
    obtained = 0
    for item in items:
        if item.optional and not item.done:
            continue
        maximum += item.weight
        if item.done:
            obtained += item.weight
    return _plain(maximum), _plain(obtained)


def weekly_forced(target: int, done_before: int, days_left: int) -> bool:
    return target - done_before >= days_left


def score(maximum: int | float, obtained: int | float) -> float | None:
    if maximum < 0 or obtained < 0 or obtained > maximum:
        raise ValueError("expected 0 <= obtained <= maximum")
    if maximum == 0:
        return None
    return obtained / maximum * 100


def mean_score(values: Iterable[float | None]) -> float | None:
    present = [value for value in values if value is not None]
    if not present:
        return None
    return sum(present) / len(present)
