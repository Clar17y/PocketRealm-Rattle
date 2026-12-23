# Small integer outcomes of JavaScript Number, v1

The [game validator](https://github.com/Clar17y/PocketRealm/blob/49b2bb4eb67f5958ea3cdd5f3f167aeb8441be31/packages/game-engine/src/casino/roulette.ts#L54-L95) uses `Number` on each element of a comma list. For this decision only three cases matter. Return an integer from 0 through 36 when the converted number equals that integer, 37 for any other non-NaN value including infinities, or 38 for NaN. Both signs of zero denote position zero. This is a classifier for a game rule, not a replacement for a general binary64 parser.

Accept up to 32 UTF-16 code units per call. This bound is independent of code point count. Strip the ECMAScript whitespace and line terminators at both ends. An empty or entirely blank token is zero. Interior whitespace, separators, lone signs and trailing unconsumed text are invalid. The [formal rules](specs/Lib.antt) specify all transitions.

## Syntax

* Unsigned prefixes 0b, 0o and 0x, in either case, demand at least one valid digit of the corresponding base. Do not accept signed prefixes. Cap their running value at 37 but keep checking later digits.
* A leading plus or minus is allowed on decimal values and the exact word `Infinity`. Decimal digits are ASCII only. A decimal point is optional. At least one digit is required across both sides of the point. An exponent starts with e or E, may have a sign and requires one or more decimal digits. No legacy octal or suffix handling.
* Accumulate the decimal coefficient exactly in an unsigned 128-bit integer. At most 32 digits can occur. Count the fractional digits and cap exponent magnitude at 400, which is enough to distinguish every outcome in this domain. The total transition functions bound intermediate values outside reachable states as well.

## Rounding

For a nonzero coefficient, combine the fractional digit count and exponent to find the net decimal scale. A nonnegative power of ten gives an integer. An input with negative sign can then only give code 37. For a denominator of 10 to the power d, use the following rules.

1. A magnitude no greater than 2 to the power −1075 rounds to zero, even with negative sign. Below d = 324 no nonzero coefficient can reach this interval. At d = 356 or above every 32-digit coefficient is inside. In between, divide the integer floor of 10^355 / 2^1075 by 10^(355−d) with integer truncation. This gives the largest coefficient rounding to zero.
2. For any other negative value return 37. If d exceeds 32 the magnitude is below 0.1 and cannot round to a positive integer. Otherwise write the exact magnitude as q plus a remainder divided by D = 10^d.
3. Within [q,q+1], for q from 1 through 36, the representable step right above q and just below q+1 is 2^(floor(log2(q))−52). Apply the corresponding half-step at each end. Below one use 2^−54 for the half-step at one. The relevant small integers are even in the binary64 significand, so both endpoint ties round to the integer. Compare the remainder and its distance to D with the integer floor of D times the half-step. Return 37 when neither endpoint in 0–36 qualifies.

The theorem should cover every code unit and termination, without delegating conversion to host code. Compare against the actual pinned Node runtime, including non-ASCII whitespace, signed, radix, exponent and malformed forms, values just around 0–36, underflow, long leading zeros and the maximum length. Equivalence to the JavaScript engine and the derivation of the arithmetic constants also need independent checks.
