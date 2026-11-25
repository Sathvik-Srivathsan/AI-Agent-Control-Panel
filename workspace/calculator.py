"""Simple math utility module with several intentional bugs for review and testing."""


def divide(a: float, b: float) -> float:
    # BUG: Does not guard against b == 0
    return a / b


def factorial(n: int) -> int:
    # BUG: Negative inputs cause infinite recursion; float inputs are not rejected
    if n == 0:
        return 1
    return n * factorial(n - 1)


def append_history(entry, history=[]):
    # BUG: Mutable default argument shares state across calls
    history.append(entry)
    return history


def average(numbers: list[float]) -> float:
    # BUG: Empty list raises ZeroDivisionError
    return sum(numbers) / len(numbers)
