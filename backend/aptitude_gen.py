import random


def _make(topic, text, answer):
    step = max(1, round(abs(answer) * 0.1))
    pool = [answer + d * step for d in (-3, -2, -1, 1, 2, 3)]
    pool = [p for p in pool if p > 0 and p != answer]
    options = random.sample(pool, 3) + [answer]
    random.shuffle(options)
    return {"topic": topic, "text": text, "options": [str(o) for o in options], "correct": options.index(answer)}


def percentages():
    p = random.choice([10, 15, 20, 25, 30, 40, 50, 60, 75])
    n = 20 * random.randint(4, 40)
    return _make("Percentages", f"What is {p}% of {n}?", p * n // 100)


def ratio():
    a, b = random.choice([(2, 3), (3, 5), (4, 5), (1, 4), (3, 7), (5, 7)])
    k = random.randint(2, 12)
    return _make("Ratio", f"Two numbers are in the ratio {a}:{b} and their sum is {k * (a + b)}. What is the larger number?", k * max(a, b))


def time_work():
    x, y, together = random.choice([(10, 15, 6), (12, 6, 4), (20, 30, 12), (30, 60, 20), (6, 3, 2),
                                    (12, 4, 3), (18, 9, 6), (24, 8, 6), (15, 30, 10)])
    return _make("Time and work", f"A can finish a job in {x} days and B can finish it in {y} days. Working together, in how many days will they finish it?", together)


def speed():
    v = random.choice(range(40, 95, 5))
    t = random.randint(2, 6)
    return _make("Speed and distance", f"A train travels {v * t} km in {t} hours. What is its speed in km/h?", v)


def series():
    if random.random() < 0.5:
        a, d = random.randint(2, 20), random.randint(2, 9)
        terms, answer = [a + i * d for i in range(4)], a + 4 * d
    else:
        a, r = random.randint(1, 5), random.choice([2, 3])
        terms, answer = [a * r ** i for i in range(4)], a * r ** 4
    return _make("Number series", "Find the next number in the series: " + ", ".join(map(str, terms)) + ", ?", answer)


def profit():
    cp = random.choice([200, 400, 500, 800, 1000])
    pct = random.choice([10, 20, 25, 30, 40])
    sp = cp * (100 + pct) // 100
    return _make("Profit and loss", f"An item is bought for Rs. {cp} and sold for Rs. {sp}. What is the profit percent?", pct)


def interest():
    p = random.randint(1, 10) * 1000
    r = random.choice([5, 8, 10, 12])
    t = random.randint(2, 5)
    return _make("Simple interest", f"What is the simple interest on Rs. {p} at {r}% per year for {t} years (in Rs.)?", p * r * t // 100)


def averages():
    nums = [random.randint(10, 60) for _ in range(4)]
    fifth = next(x for x in range(10, 61) if (sum(nums) + x) % 5 == 0)
    avg = (sum(nums) + fifth) // 5
    return _make("Averages", f"The average of five numbers is {avg}. Four of them are {', '.join(map(str, nums))}. What is the fifth number?", fifth)


GENERATORS = [percentages, ratio, time_work, speed, series, profit, interest, averages]


def generate(n):
    out = []
    while len(out) < n:
        order = GENERATORS[:]
        random.shuffle(order)
        for g in order:
            if len(out) == n:
                break
            out.append(g())
    return out