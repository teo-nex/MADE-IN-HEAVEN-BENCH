# SPDX-License-Identifier: CC0-1.0
if __package__:
    from .paired import interval
else:
    from paired import interval
assert interval([[1, 1], [0]], seed=7, n=1000) == (0.5, 0.0, 1.0)
assert interval([[1, 0, -1]], seed=7, n=1000) == (0.0, None, None)
a = interval([[1, 2], [-1], [1]], seed=44, n=500)
assert a == interval([[1, 2], [-1], [1]], seed=44, n=500) and a[1] < a[0] < a[2]
for bad in ([], [[]], [[float("nan")]], [[True]], [["0"]]):
    try:
        interval(bad)
    except ValueError:
        pass
    else:
        raise AssertionError(bad)
