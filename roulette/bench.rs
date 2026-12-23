//! Safe Rust benchmark worker for roulette bet validation, slot color, and settlement.
#![forbid(unsafe_code)]

use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 120_000;

const U32_BOUNDS: [(u32, u32); 9] = [
    (0, 9),    // kind
    (0, 1001), // amount
    (0, 1),    // integer
    (0, 1),    // shape
    (0, 37),   // a
    (0, 37),   // b
    (0, 37),   // c
    (0, 37),   // d
    (0, 36),   // n
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    kind: u32,
    amount: u32,
    integer: u32,
    shape: u32,
    a: u32,
    b: u32,
    c: u32,
    d: u32,
    n: u32,
}

#[derive(Clone, Copy)]
struct OutputRow {
    reason: u32,
    color: u32,
    won: u32,
    payout: u32,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            reason: u32::MAX,
            color: u32::MAX,
            won: u32::MAX,
            payout: u32::MAX,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, field: usize) -> u32 {
    let val = parse_u32(data, at, delimiter);
    let (min, max) = U32_BOUNDS[field];
    assert!(
        val >= min && val <= max,
        "Field {field} out of bounds: {val}"
    );
    val
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("bet.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        row.kind = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.amount = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.integer = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.shape = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.a = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.b = parse_u32_bounded(&data, &mut at, b'\t', 5);
        row.c = parse_u32_bounded(&data, &mut at, b'\t', 6);
        row.d = parse_u32_bounded(&data, &mut at, b'\t', 7);
        row.n = parse_u32_bounded(&data, &mut at, b'\n', 8);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn slot_color(n: u32) -> u32 {
    if n == 0 {
        return 0;
    }
    if n <= 10 || (19..=28).contains(&n) {
        if n & 1 == 1 {
            1
        } else {
            2
        }
    } else if n & 1 == 0 {
        1
    } else {
        2
    }
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let color = slot_color(inp.n);
        let mut reason = 0u32;
        let mut won = 0u32;
        let mut payout = 0u32;

        if inp.integer == 0 || inp.amount < 1 {
            reason = 1;
        } else if inp.amount > 1000 {
            reason = 2;
        } else {
            match inp.kind {
                0 => {
                    if inp.a > 36 {
                        reason = 3;
                    } else if inp.n == inp.a {
                        won = 1;
                        payout = inp.amount * 36;
                    }
                }
                1 => {
                    if inp.shape == 0 {
                        reason = 4;
                    } else if inp.a > 36 || inp.b > 36 {
                        reason = 5;
                    } else {
                        let lo = inp.a.min(inp.b);
                        let hi = inp.a.max(inp.b);
                        let adjacent = lo != hi
                            && if lo == 0 {
                                hi <= 3
                            } else {
                                hi == lo + 3 || (hi == lo + 1 && lo % 3 != 0)
                            };
                        if !adjacent {
                            reason = 5;
                        } else if inp.n == inp.a || inp.n == inp.b {
                            won = 1;
                            payout = inp.amount * 18;
                        }
                    }
                }
                2 => {
                    if color == 1 {
                        won = 1;
                        payout = inp.amount * 2;
                    }
                }
                3 => {
                    if color == 2 {
                        won = 1;
                        payout = inp.amount * 2;
                    }
                }
                4 => {
                    if inp.n > 0 && (inp.n & 1) == 1 {
                        won = 1;
                        payout = inp.amount * 2;
                    }
                }
                5 => {
                    if inp.n > 0 && (inp.n & 1) == 0 {
                        won = 1;
                        payout = inp.amount * 2;
                    }
                }
                6 => {
                    if inp.a < 1 || inp.a > 3 {
                        reason = 6;
                    } else if inp.n > 0 && inp.n > (inp.a - 1) * 12 && inp.n <= inp.a * 12 {
                        won = 1;
                        payout = inp.amount * 3;
                    }
                }
                7 => {
                    if inp.a < 1 || inp.a > 3 {
                        reason = 7;
                    } else if inp.n > 0 && ((inp.n - 1) % 3) + 1 == inp.a {
                        won = 1;
                        payout = inp.amount * 3;
                    }
                }
                8 => {
                    if inp.shape == 0 {
                        reason = 8;
                    } else if inp.a > 36 || inp.b > 36 || inp.c > 36 || inp.d > 36 {
                        reason = 9;
                    } else {
                        let min_v = inp.a.min(inp.b).min(inp.c).min(inp.d);
                        let max_v = inp.a.max(inp.b).max(inp.c).max(inp.d);
                        let valid_corner = (1..=32).contains(&min_v)
                            && min_v % 3 != 0
                            && max_v - min_v == 4
                            && ((1u32 << (inp.a - min_v))
                                | (1u32 << (inp.b - min_v))
                                | (1u32 << (inp.c - min_v))
                                | (1u32 << (inp.d - min_v)))
                                == 27;
                        if !valid_corner {
                            reason = 9;
                        } else if inp.n == inp.a || inp.n == inp.b || inp.n == inp.c || inp.n == inp.d {
                            won = 1;
                            payout = inp.amount * 9;
                        }
                    }
                }
                _ => {
                    reason = 10;
                }
            }
        }

        *out = OutputRow {
            reason,
            color,
            won,
            payout,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += u64::from(row.reason)
            + u64::from(row.color)
            + u64::from(row.won)
            + u64::from(row.payout);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("bet.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.reason,
                row.color,
                row.won,
                row.payout
            )?;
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
    let mut outputs = vec![OutputRow::sentinel(); ROWS];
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
