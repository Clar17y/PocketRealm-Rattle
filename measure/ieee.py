"""Integer pairs for independent checks of bounded binary64 calculations."""
from raid.model import binary64
from resources.model import bits

ZERO = (0, 1)
ONE = (1, 1)


def decode(raw):
    """Convert a finite, nonnegative binary64 bit pattern to an exact fraction."""
    if not 0 <= raw < 0x7ff0000000000000:
        raise ValueError("Expected a nonnegative finite value")
    exponent, fraction = divmod(raw, 1 << 52)
    if not exponent:
        return fraction, 1 << 1074
    shift = exponent - 1075
    return ((1 << 52) + fraction) << max(0, shift), 1 << max(0, -shift)


def rounded(n, d=1):
    """Round signed ratios of magnitude below 2**52, including subnormals."""
    if d <= 0 or abs(n) >= d << 52:
        raise ValueError("Out of range for this model")
    if n < 0:
        p, q = rounded(-n, d)
        return -p, q
    if n == 0:
        return ZERO
    if n << 1022 < d:
        units, remainder = divmod(n << 1074, d)
        if 2*remainder > d or (2*remainder == d and units % 2):
            units += 1
        return units, 1 << 1074
    return binary64(n, d)


def add(a, b):
    return rounded(a[0]*b[1] + b[0]*a[1], a[1]*b[1])


def sub(a, b):
    return rounded(a[0]*b[1] - b[0]*a[1], a[1]*b[1])


def mul(a, b):
    return rounded(a[0]*b[0], a[1]*b[1])


def minimum(a, b):
    return a if a[0]*b[1] < b[0]*a[1] else b
