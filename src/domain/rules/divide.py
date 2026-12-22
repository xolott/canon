from math import dist


def divide(a, b, count):
    if count < 1:
        raise ValueError('Division count must be positive')

    if dist(a, b) == 0:
        raise ValueError('Cannot divide a zero-length measurement')

    return [
        tuple(
            start + (end - start) * (i / count)
            for start, end in zip(a, b)
        )
        for i in range(count + 1)
    ]
