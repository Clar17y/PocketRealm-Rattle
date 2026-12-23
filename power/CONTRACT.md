# A native compatibility path for two game curves, v1

The [accuracy experiment](../accuracy/results/REPORT.md) and [exploration experiment](../exploration/results/REPORT.md) exposed binary64 differences between Node 24.24.0 and native Rattle. Keep both original experiments untouched. Test a second implementation for this specific Linux runtime, including the exact choices of operations and coefficients. Do not read the recorded power, the answer or an exception list in the native implementation.

## Domains

* Combat uses the [four hit modes](../accuracy/CONTRACT.md), their rounded positive score ratios and the binary64 exponents 2.4, 1.5, 1.8 and 1.35. Accept bases from 2⁻⁵⁴ through 2²⁰ inclusive. This contains every ratio in the earlier score domain.
* Exploration uses the [original probability rules](../exploration/CONTRACT.md). For the power branch, take a base from 2⁻⁵⁴ through 1 inclusive and an exactly represented positive integer exponent through 2,500. The base is one minus a binary64 probability strictly between zero and one, rounded once. An inactive branch must keep the original result without calling this kernel. A caller checks applicable inputs and handles the existing early returns.
* The public numerical interface takes two unsigned 64-bit binary64 encodings. For the accepted inputs return a binary64 power, matching every bit including signed zero and subnormals. No tolerance or alternate decision at a tie. The numerical specification defines a total sequence of operations. No compatibility claim outside the two domains.

## Algorithm

[V8 on the pinned Node version](https://github.com/nodejs/node/blob/v24.24.0/deps/v8/src/numbers/ieee754.cc) has a standard-library path with an explicit square. The target here is its observed default behavior on Linux x86-64 with glibc 2.39 and hardware fused multiply-add. The alternative uses the published [Arm scalar power method](https://github.com/ARM-software/optimized-routines/blob/v23.01/math/pow.c) with 128 rows for each reduction, log polynomial order eight and exp order five. Preserve the explicit fused operations in the [formal graph](specs/Lib.antt). A multiply-add rounds once. Every separate addition, subtraction and multiplication rounds independently to binary64, nearest with ties to even.

1. Exponent one returns the base. Exponent two returns the rounded product of the base with itself. Use the following steps for the other inputs.
2. Reduce the base to a binary exponent and a normalized significand in the interval starting at the bits `0x3fe6955500000000` and ending at twice that value, exclusive. Use the top seven bits of the offset within that interval for the [log table](https://github.com/ARM-software/optimized-routines/blob/v23.01/math/pow_log_data.c). The entries are reciprocal, high logarithm and tail. Recover the logarithm as a high part and a residual, then multiply by the exponent while recovering the rounding error of the high product.
3. For a high product of at most −1,024 return positive zero. For magnitude below 2⁻⁵⁴ return one plus the high product. Otherwise round to a multiple of ln(2)/128 by adding the shift inside one fused operation. The low seven bits select a row of the [exp table](https://github.com/ARM-software/optimized-routines/blob/v23.01/math/exp_data.c). Use that row's adjusted scale bits and tail, subtract the step using split constants and evaluate the polynomial on the remainder. Use unsigned 64-bit modular arithmetic for the scale word.
4. At or below −512, first raise the scale by 1,022 binary exponents, use the compensated sum below one, then scale by 2⁻¹⁰²². This preserves subnormal behavior. Otherwise combine the scale and correction with a single fused operation. Positive overflow lies outside the stated domains.

The goal is a source theorem for the complete numerical graph, including table positions and final selection. This does not prove an analytical error bound, correct rounding of the mathematical real power or equivalence to any external runtime. Test compatibility separately. Recompute the old input pairs from their pinned fixtures and compare powers, final chances and directed decisions. Also test unseen ratios and exploration inputs, table-boundary neighbors, the square, subnormal and zero outputs. Retain and report any discrepancy. Use the same arithmetic in the alternative implementation under this frozen specification.

## Source and license

The scalar method and table data are adapted from Arm Optimized Routines v23.01. Copyright (c) 2018–2020, Arm Limited. We use the MIT option of the [upstream license](https://github.com/ARM-software/optimized-routines/blob/v23.01/LICENSE). The formal graph, specialization to the game domains and tests belong to this study.

```text
MIT License
-----------

Copyright (c) 1999-2022, Arm Limited.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
