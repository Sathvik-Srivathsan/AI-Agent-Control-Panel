def greet(name: str) -> str:
    return f"hello, {name}!"


def add(a, b):
    return a + b


def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def main():
    print(greet("workspace"))
    print("2 + 3 =", add(2, 3))
    print("fib(6) =", fib(6))


if __name__ == "__main__":
    main()
