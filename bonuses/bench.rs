//! Safe Rust benchmark worker for equipment bonus selection and accumulation.
use std::env;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 100_000;
const MAX_BASE: u32 = 1_000_000;
const MAX_DRAW_BITS: u64 = 4_607_182_418_800_017_407;
const MAX_EXPLICIT_DRAW: f64 = 0.999_999_999;

const HEADER_BOUNDS: [(u32, u32); 4] = [
    (0, 2),  // kind
    (0, 12), // slot
    (0, 4),  // tier
    (0, 1),  // supplied
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    kind: u32,
    slot: u32,
    tier: u32,
    supplied: u32,
    base: [u32; 10],
    draws: [f64; 8],
}

#[derive(Clone, Copy)]
struct OutputRow {
    code: u32,
    width: u32,
    n: u32,
    used: u32,
    keys: [u32; 4],
    amounts: [f64; 4],
    totals: [f64; 12],
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            code: u32::MAX,
            width: u32::MAX,
            n: u32::MAX,
            used: u32::MAX,
            keys: [u32::MAX; 4],
            amounts: [f64::from_bits(u64::MAX); 4],
            totals: [f64::from_bits(u64::MAX); 12],
        }
    }
}

fn parse_u64(data: &[u8], at: &mut usize, delimiter: u8) -> u64 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("Integer overflow in TSV");
        *at += 1;
    }
    assert!(
        *at > start && *at < data.len() && data[*at] == delimiter,
        "Malformed TSV"
    );
    *at += 1;
    n
}

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: u32, max: u32) -> u32 {
    let raw = parse_u64(data, at, delimiter);
    assert!(
        raw >= u64::from(min) && raw <= u64::from(max),
        "Field out of bounds: {raw}"
    );
    raw as u32
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("bonus.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.kind = parse_u32_bounded(&data, &mut at, b'\t', HEADER_BOUNDS[0].0, HEADER_BOUNDS[0].1);
        row.slot = parse_u32_bounded(&data, &mut at, b'\t', HEADER_BOUNDS[1].0, HEADER_BOUNDS[1].1);
        row.tier = parse_u32_bounded(&data, &mut at, b'\t', HEADER_BOUNDS[2].0, HEADER_BOUNDS[2].1);
        row.supplied =
            parse_u32_bounded(&data, &mut at, b'\t', HEADER_BOUNDS[3].0, HEADER_BOUNDS[3].1);

        for b in &mut row.base {
            *b = parse_u32_bounded(&data, &mut at, b'\t', 0, MAX_BASE);
        }

        for (d_idx, d) in row.draws.iter_mut().enumerate() {
            let delim = if d_idx + 1 == 8 { b'\n' } else { b'\t' };
            let bits = parse_u64(&data, &mut at, delim);
            assert!(bits <= MAX_DRAW_BITS, "Draw bits out of bounds: {bits}");
            *d = f64::from_bits(bits);
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn fill_pool(kind: u32, slot: u32, base: &[u32; 10], pool: &mut [u32; 7]) -> usize {
    if kind == 0 {
        return 0;
    }
    let mut width = 0usize;
    match slot {
        0 => {
            if kind == 1 {
                if base[0] > 0 {
                    pool[width] = 1;
                    width += 1;
                }
                if base[1] > 0 {
                    pool[width] = 2;
                    width += 1;
                }
                if base[2] > 0 {
                    pool[width] = 3;
                    width += 1;
                }
                if width == 0 {
                    pool[0] = 1;
                    pool[1] = 2;
                    pool[2] = 3;
                    width = 3;
                }
            } else {
                if base[3] > 0 {
                    pool[width] = 4;
                    width += 1;
                }
                if base[4] > 0 {
                    pool[width] = 5;
                    width += 1;
                }
                if width == 0 {
                    pool[0] = 4;
                    pool[1] = 5;
                    width = 2;
                }
            }
            pool[width] = 6;
            pool[width + 1] = 7;
            pool[width + 2] = 8;
            width + 3
        }
        1 => {
            if base[0] > 0 {
                pool[width] = 1;
                width += 1;
            }
            if base[1] > 0 {
                pool[width] = 2;
                width += 1;
            }
            if base[2] > 0 {
                pool[width] = 3;
                width += 1;
            }
            if width == 0 {
                pool[0] = 1;
                pool[1] = 2;
                pool[2] = 3;
                width = 3;
            }
            pool[width] = 10;
            pool[width + 1] = 11;
            pool[width + 2] = 7;
            pool[width + 3] = 8;
            width + 4
        }
        2 => {
            pool[..5].copy_from_slice(&[4, 9, 6, 5, 8]);
            5
        }
        3 => {
            pool[..5].copy_from_slice(&[4, 9, 5, 7, 8]);
            5
        }
        4 => {
            pool[..4].copy_from_slice(&[4, 9, 5, 8]);
            4
        }
        5 => {
            pool[..5].copy_from_slice(&[4, 9, 5, 6, 8]);
            5
        }
        6 => {
            pool[..4].copy_from_slice(&[6, 4, 9, 8]);
            4
        }
        7 => {
            pool[..5].copy_from_slice(&[10, 7, 11, 1, 8]);
            5
        }
        8 => {
            pool[..3].copy_from_slice(&[5, 8, 7]);
            3
        }
        9 => {
            pool[..5].copy_from_slice(&[4, 9, 5, 8, 12]);
            5
        }
        10 => {
            pool[..5].copy_from_slice(&[8, 7, 10, 11, 6]);
            5
        }
        11 => {
            pool[..6].copy_from_slice(&[8, 7, 6, 10, 11, 5]);
            6
        }
        12 => {
            pool[..2].copy_from_slice(&[12, 8]);
            2
        }
        _ => unreachable!(),
    }
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    let mut pool = [0u32; 7];
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let width = fill_pool(inp.kind, inp.slot, &inp.base, &mut pool);
        let mut code = 0u32;
        for &k in pool[..width].iter().rev() {
            code = code * 16 + k;
        }

        let n = if width > 0 { inp.tier as usize } else { 0 };
        let used = if inp.supplied != 0 { 0 } else { (2 * n) as u32 };

        let mut keys = [0u32; 4];
        let mut amounts = [0.0_f64; 4];
        let mut totals = [0.0_f64; 12];

        for p in 0..n {
            let mut stat_draw = inp.draws[2 * p];
            let mut amt_draw = inp.draws[2 * p + 1];
            if inp.supplied != 0 {
                if stat_draw > MAX_EXPLICIT_DRAW {
                    stat_draw = MAX_EXPLICIT_DRAW;
                }
                if amt_draw > MAX_EXPLICIT_DRAW {
                    amt_draw = MAX_EXPLICIT_DRAW;
                }
            }
            let idx = (stat_draw * (width as f64)).floor() as usize;
            let key = pool[idx];
            let value = if key == 10 {
                let pct = 0.03_f64 + amt_draw * (0.05_f64 - 0.03_f64);
                (pct * 100.0_f64).round() / 100.0_f64
            } else if key == 11 {
                let pct = 0.10_f64 + amt_draw * (0.20_f64 - 0.10_f64);
                (pct * 100.0_f64).round() / 100.0_f64
            } else {
                let pct = 0.10_f64 + amt_draw * (0.30_f64 - 0.10_f64);
                let base_idx = if key <= 9 { (key - 1) as usize } else { 9 };
                let stat_base = f64::from(inp.base[base_idx]);
                (stat_base * pct).round().max(1.0_f64)
            };
            keys[p] = key;
            amounts[p] = value;
            totals[(key - 1) as usize] += value;
        }

        *out = OutputRow {
            code,
            width: width as u32,
            n: n as u32,
            used,
            keys,
            amounts,
            totals,
        };
    }
}

#[inline]
fn fold_f64(val: f64) -> u64 {
    let bits = val.to_bits();
    (bits >> 32) ^ (bits & 0xffff_ffff)
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let mut row_sum = u64::from(row.code)
            + u64::from(row.width)
            + u64::from(row.n)
            + u64::from(row.used)
            + u64::from(row.keys[0])
            + u64::from(row.keys[1])
            + u64::from(row.keys[2])
            + u64::from(row.keys[3])
            + fold_f64(row.amounts[0])
            + fold_f64(row.amounts[1])
            + fold_f64(row.amounts[2])
            + fold_f64(row.amounts[3]);
        for &t in &row.totals {
            row_sum += fold_f64(t);
        }
        sum += row_sum;
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("bonus.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.code,
                row.width,
                row.n,
                row.used,
                row.keys[0],
                row.amounts[0].to_bits(),
                row.keys[1],
                row.amounts[1].to_bits(),
                row.keys[2],
                row.amounts[2].to_bits(),
                row.keys[3],
                row.amounts[3].to_bits(),
                row.totals[0].to_bits(),
                row.totals[1].to_bits(),
                row.totals[2].to_bits(),
                row.totals[3].to_bits(),
                row.totals[4].to_bits(),
                row.totals[5].to_bits(),
                row.totals[6].to_bits(),
                row.totals[7].to_bits(),
                row.totals[8].to_bits(),
                row.totals[9].to_bits(),
                row.totals[10].to_bits(),
                row.totals[11].to_bits(),
            )?;
        }
        out.flush()?;
    }
    Ok(())
}

fn main() -> io::Result<()> {
    if env::args_os().nth(1).is_some() {
        panic!("Usage: bench (no arguments)");
    }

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
