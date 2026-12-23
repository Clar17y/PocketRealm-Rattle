//! Safe Rust benchmark worker for raw wheel value validation.
#![forbid(unsafe_code)]

use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 120_000;
const MAX_UNITS: usize = 32;

#[derive(Clone, Copy)]
struct InputRow {
    kind: u8,
    len: u8,
    amount_bits: u64,
    units: [u16; MAX_UNITS],
}

impl Default for InputRow {
    fn default() -> Self {
        Self {
            kind: 0,
            len: 0,
            amount_bits: 0,
            units: [0; MAX_UNITS],
        }
    }
}

fn parse_u32(data: &[u8], at: &mut usize, delimiter: u8) -> u32 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("Integer overflow in TSV");
        assert!(n <= u64::from(u32::MAX), "Integer overflow in TSV");
        *at += 1;
    }
    assert!(
        *at > start && *at < data.len() && data[*at] == delimiter,
        "Malformed TSV"
    );
    *at += 1;
    n as u32
}

fn parse_u64(data: &[u8], at: &mut usize, delimiter: u8) -> u64 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("u64 overflow in TSV");
        *at += 1;
    }
    assert!(
        *at > start && *at < data.len() && data[*at] == delimiter,
        "Malformed TSV"
    );
    *at += 1;
    n
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("value.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        let kind = parse_u32(&data, &mut at, b'\t');
        assert!(kind <= 9, "Kind out of bounds: {kind}");
        row.kind = kind as u8;

        row.amount_bits = parse_u64(&data, &mut at, b'\t');

        let mut len: u32 = 0;
        let len_start = at;
        while at < data.len() && data[at].is_ascii_digit() {
            len = len * 10 + u32::from(data[at] - b'0');
            assert!(len <= MAX_UNITS as u32, "Length out of bounds: {len}");
            at += 1;
        }
        let len_delim = if len == 0 { b'\n' } else { b'\t' };
        assert!(
            at > len_start && at < data.len() && data[at] == len_delim,
            "Malformed TSV"
        );
        at += 1;
        row.len = len as u8;

        let n = len as usize;
        for j in 0..n {
            let delim = if j + 1 == n { b'\n' } else { b'\t' };
            let u = parse_u32(&data, &mut at, delim);
            assert!(u <= 0xffff, "Code unit out of bounds: {u}");
            row.units[j] = u as u16;
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn is_es_whitespace(u: u16) -> bool {
    matches!(
        u,
        0x0009..=0x000D
            | 0x0020
            | 0x00A0
            | 0x1680
            | 0x2000..=0x200A
            | 0x2028
            | 0x2029
            | 0x202F
            | 0x205F
            | 0x3000
            | 0xFEFF
    )
}

/// Exact decimal `parseInt(s, 10)` for straight bets (`0..=36`).
#[inline]
fn parse_straight(units: &[u16]) -> bool {
    let mut i = 0;
    while i < units.len() && is_es_whitespace(units[i]) {
        i += 1;
    }
    if i == units.len() {
        return false;
    }
    let mut neg = false;
    if units[i] == u16::from(b'+') {
        i += 1;
    } else if units[i] == u16::from(b'-') {
        neg = true;
        i += 1;
    }
    if i == units.len() || units[i] < u16::from(b'0') || units[i] > u16::from(b'9') {
        return false;
    }
    let mut val = 0u32;
    while i < units.len() {
        let u = units[i];
        if u < u16::from(b'0') || u > u16::from(b'9') {
            break;
        }
        if val <= 36 {
            val = val * 10 + u32::from(u - u16::from(b'0'));
        }
        i += 1;
    }
    if val > 36 {
        return false;
    }
    !(neg && val > 0)
}

/// Exact `Number(s)` classifier returning `0..=36`, `37` (other finite/infinite), or `38` (NaN).
fn classify_number(units: &[u16]) -> u8 {
    let mut start = 0;
    let mut end = units.len();
    while start < end && is_es_whitespace(units[start]) {
        start += 1;
    }
    while end > start && is_es_whitespace(units[end - 1]) {
        end -= 1;
    }
    if start == end {
        return 0;
    }

    let trimmed = &units[start..end];
    let mut ascii = [0u8; MAX_UNITS];
    for (idx, &u) in trimmed.iter().enumerate() {
        if u > 0x7f {
            return 38;
        }
        ascii[idx] = u as u8;
    }
    let s = &ascii[..trimmed.len()];

    // Unsigned radix prefixes 0b, 0o, 0x (no sign allowed).
    if s.len() >= 2 && s[0] == b'0' {
        let base = match s[1] {
            b'b' | b'B' => 2u32,
            b'o' | b'O' => 8u32,
            b'x' | b'X' => 16u32,
            _ => 0u32,
        };
        if base != 0 {
            if s.len() == 2 {
                return 38;
            }
            let mut val = 0u32;
            for &b in &s[2..] {
                let digit = match b {
                    b'0'..=b'9' => u32::from(b - b'0'),
                    b'a'..=b'f' => u32::from(b - b'a' + 10),
                    b'A'..=b'F' => u32::from(b - b'A' + 10),
                    _ => return 38,
                };
                if digit >= base {
                    return 38;
                }
                if val <= 36 {
                    val = (val * base + digit).min(37);
                }
            }
            return val as u8;
        }
    }

    let mut pos = 0;
    if s[0] == b'+' || s[0] == b'-' {
        pos = 1;
    }
    let rest = &s[pos..];
    if rest.is_empty() {
        return 38;
    }

    if rest == b"Infinity" {
        return 37;
    }

    // Strict decimal syntax check before f64::from_str.
    let mut i = 0;
    let mut has_digits = false;
    while i < rest.len() && rest[i].is_ascii_digit() {
        has_digits = true;
        i += 1;
    }
    if i < rest.len() && rest[i] == b'.' {
        i += 1;
        while i < rest.len() && rest[i].is_ascii_digit() {
            has_digits = true;
            i += 1;
        }
    }
    if !has_digits {
        return 38;
    }
    if i < rest.len() {
        if rest[i] != b'e' && rest[i] != b'E' {
            return 38;
        }
        i += 1;
        if i < rest.len() && (rest[i] == b'+' || rest[i] == b'-') {
            i += 1;
        }
        if i == rest.len() || !rest[i].is_ascii_digit() {
            return 38;
        }
        while i < rest.len() && rest[i].is_ascii_digit() {
            i += 1;
        }
    }
    if i != rest.len() {
        return 38;
    }

    let Ok(str_s) = std::str::from_utf8(s) else {
        return 38;
    };
    let Ok(val) = str_s.parse::<f64>() else {
        return 38;
    };
    if val.is_nan() {
        return 38;
    }
    if val.is_finite() && val.fract() == 0.0 && (0.0..=36.0).contains(&val) {
        val.abs() as u8
    } else {
        37
    }
}

#[inline]
fn eq_ascii(units: &[u16], expected: &[u8]) -> bool {
    if units.len() != expected.len() {
        return false;
    }
    for (&u, &b) in units.iter().zip(expected.iter()) {
        if u != u16::from(b) {
            return false;
        }
    }
    true
}

fn run(inputs: &[InputRow], outputs: &mut [u32]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let amount = f64::from_bits(inp.amount_bits);
        let res = if !amount.is_finite() || amount.fract() != 0.0 || amount < 1.0 {
            1
        } else if amount > 1000.0 {
            2
        } else {
            let units = &inp.units[..usize::from(inp.len)];
            match inp.kind {
                0 => {
                    if parse_straight(units) {
                        0
                    } else {
                        3
                    }
                }
                1 => {
                    let mut c1 = None;
                    let mut extra = false;
                    for (idx, &u) in units.iter().enumerate() {
                        if u == u16::from(b',') {
                            if c1.is_none() {
                                c1 = Some(idx);
                            } else {
                                extra = true;
                                break;
                            }
                        }
                    }
                    if extra {
                        4
                    } else if let Some(p1) = c1 {
                        let a = classify_number(&units[..p1]);
                        let b = classify_number(&units[p1 + 1..]);
                        if a == 38 || b == 38 {
                            4
                        } else if a > 36 || b > 36 {
                            5
                        } else {
                            let lo = a.min(b);
                            let hi = a.max(b);
                            let adjacent = lo != hi
                                && if lo == 0 {
                                    hi <= 3
                                } else {
                                    hi == lo + 3 || (hi == lo + 1 && lo % 3 != 0)
                                };
                            if adjacent { 0 } else { 5 }
                        }
                    } else {
                        4
                    }
                }
                2..=5 => 0,
                6 => {
                    if eq_ascii(units, b"1-12")
                        || eq_ascii(units, b"13-24")
                        || eq_ascii(units, b"25-36")
                    {
                        0
                    } else {
                        6
                    }
                }
                7 => {
                    if eq_ascii(units, b"col1")
                        || eq_ascii(units, b"col2")
                        || eq_ascii(units, b"col3")
                    {
                        0
                    } else {
                        7
                    }
                }
                8 => {
                    let mut commas = [0usize; 3];
                    let mut count = 0usize;
                    let mut extra = false;
                    for (idx, &u) in units.iter().enumerate() {
                        if u == u16::from(b',') {
                            if count < 3 {
                                commas[count] = idx;
                                count += 1;
                            } else {
                                extra = true;
                                break;
                            }
                        }
                    }
                    if extra || count != 3 {
                        8
                    } else {
                        let a = classify_number(&units[..commas[0]]);
                        let b = classify_number(&units[commas[0] + 1..commas[1]]);
                        let c = classify_number(&units[commas[1] + 1..commas[2]]);
                        let d = classify_number(&units[commas[2] + 1..]);
                        if a == 38 || b == 38 || c == 38 || d == 38 {
                            8
                        } else if a > 36 || b > 36 || c > 36 || d > 36 {
                            9
                        } else {
                            let min_v = a.min(b).min(c).min(d);
                            let max_v = a.max(b).max(c).max(d);
                            let valid_corner = (1..=32).contains(&min_v)
                                && min_v % 3 != 0
                                && max_v - min_v == 4
                                && ((1u32 << (a - min_v))
                                    | (1u32 << (b - min_v))
                                    | (1u32 << (c - min_v))
                                    | (1u32 << (d - min_v)))
                                    == 27;
                            if valid_corner { 0 } else { 9 }
                        }
                    }
                }
                _ => 10,
            }
        };
        *out = res;
    }
}

fn checksum(outputs: &[u32]) -> u64 {
    outputs.iter().map(|&v| u64::from(v)).sum()
}

fn dump(outputs: &[u32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("value.rust.tsv")?);
        for (i, &reason) in outputs.iter().enumerate() {
            writeln!(out, "{}\t{}", i + 1, reason)?;
        }
        out.flush()?;
    }
    Ok(())
}

fn main() -> io::Result<()> {
    println!("START");
    io::stdout().flush()?;
    let start = Instant::now();
    let inputs = load()?;
    let parse_ns = start.elapsed().as_nanos();
    let mut outputs = vec![u32::MAX; ROWS];
    println!("READY {}", parse_ns);
    io::stdout().flush()?;

    for command in io::stdin().lines() {
        let command = command?;
        match command.as_str() {
            "RUN" => {
                let begin = Instant::now();
                run(&inputs, &mut outputs);
                let elapsed_ns = begin.elapsed().as_nanos();
                println!("RESULT {} {}", elapsed_ns, checksum(&outputs));
            }
            "DUMP" => {
                dump(&outputs)?;
                println!("DUMPED");
            }
            "QUIT" => break,
            _ => panic!("Unknown benchmark command"),
        }
        io::stdout().flush()?;
    }

    Ok(())
}
