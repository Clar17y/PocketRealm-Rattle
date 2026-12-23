//! Safe Rust benchmark worker for crafting crit + rarity bonus chain.
use std::env;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 100_000;
const MAX_BASE: u32 = 1_000_000;
const MAX_LUCK: u32 = 1_000_000;
const MAX_DRAW_BITS: u64 = 4_607_182_418_800_017_407;

#[derive(Clone, Copy, Default)]
struct InputRow {
    kind: u32,
    slot: u32,
    base: [u32; 10],
    skill: u32,
    need: u32,
    luck: u32,
    champion: u32,
    draws: [f64; 9],
}

#[derive(Clone, Copy)]
struct OutputRow {
    tier: u32,
    is_crit: u32,
    crit_chance: f64,
    rare_chance: f64,
    epic_chance: f64,
    init_key: u32,
    init_amount: f64,
    initial_draws: u32,
    total_draws: u32,
    slot_count: u32,
    totals: [f64; 12],
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            tier: u32::MAX,
            is_crit: u32::MAX,
            crit_chance: f64::from_bits(u64::MAX),
            rare_chance: f64::from_bits(u64::MAX),
            epic_chance: f64::from_bits(u64::MAX),
            init_key: u32::MAX,
            init_amount: f64::from_bits(u64::MAX),
            initial_draws: u32::MAX,
            total_draws: u32::MAX,
            slot_count: u32::MAX,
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
    let data = fs::read("chain.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.kind = parse_u32_bounded(&data, &mut at, b'\t', 0, 2);
        row.slot = parse_u32_bounded(&data, &mut at, b'\t', 0, 12);

        for b in &mut row.base {
            *b = parse_u32_bounded(&data, &mut at, b'\t', 0, MAX_BASE);
        }

        row.skill = parse_u32_bounded(&data, &mut at, b'\t', 0, 100);
        row.need = parse_u32_bounded(&data, &mut at, b'\t', 0, 100);
        row.luck = parse_u32_bounded(&data, &mut at, b'\t', 0, MAX_LUCK);
        row.champion = parse_u32_bounded(&data, &mut at, b'\t', 0, 1);

        for (d_idx, d) in row.draws.iter_mut().enumerate() {
            let delim = if d_idx + 1 == 9 { b'\n' } else { b'\t' };
            let bits = parse_u64(&data, &mut at, delim);
            assert!(bits <= MAX_DRAW_BITS, "Draw bits out of bounds: {bits}");
            *d = f64::from_bits(bits);
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn clamp_chance(val: f64, low: f64, high: f64) -> f64 {
    val.min(high).max(low)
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

#[inline]
fn roll_amount(key: u32, amt_draw: f64, base: &[u32; 10]) -> f64 {
    if key == 10 {
        let pct = 0.03_f64 + amt_draw * (0.05_f64 - 0.03_f64);
        (pct * 100.0_f64).round() / 100.0_f64
    } else if key == 11 {
        let pct = 0.10_f64 + amt_draw * (0.20_f64 - 0.10_f64);
        (pct * 100.0_f64).round() / 100.0_f64
    } else {
        let pct = 0.10_f64 + amt_draw * (0.30_f64 - 0.10_f64);
        let base_idx = if key <= 9 { (key - 1) as usize } else { 9 };
        let stat_base = f64::from(base[base_idx]);
        (stat_base * pct).round().max(1.0_f64)
    }
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    let mut pool = [0u32; 7];
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let factor = if inp.champion != 0 { 1.1_f64 } else { 1.0_f64 };
        let luck_f = f64::from(inp.luck);
        let delta = f64::from(inp.skill) - f64::from(inp.need);

        let pre_crit = clamp_chance((0.05_f64 + delta * 0.01_f64) + luck_f * 0.002_f64, 0.01, 0.5);
        let pre_rare = clamp_chance((0.005_f64 + delta * 0.001_f64) + luck_f * 0.0005_f64, 0.0, 0.04);
        let pre_epic = clamp_chance((0.0005_f64 + delta * 0.0001_f64) + luck_f * 0.00005_f64, 0.0, 0.004);

        let crit_chance = clamp_chance(pre_crit * factor, 0.01, 0.5);
        let rare_chance = clamp_chance(pre_rare * factor, 0.0, 0.04);
        let epic_chance = clamp_chance(pre_epic * factor, 0.0, 0.004);

        let width = fill_pool(inp.kind, inp.slot, &inp.base, &mut pool);

        let mut tier = 0u32;
        let mut is_crit = 0u32;
        let mut init_key = 0u32;
        let mut init_amount = 0.0_f64;
        let mut initial_draws = 0u32;
        let mut total_draws = 0u32;
        let mut totals = [0.0_f64; 12];

        if width > 0 {
            let crit_draw = inp.draws[0];
            if crit_draw < crit_chance {
                is_crit = 1;
                tier = if crit_draw < epic_chance {
                    3
                } else if crit_draw < rare_chance {
                    2
                } else {
                    1
                };
                let init_idx = (inp.draws[1] * (width as f64)).floor() as usize;
                init_key = pool[init_idx];
                init_amount = roll_amount(init_key, inp.draws[2], &inp.base);
                initial_draws = 3;
                total_draws = 3 + 2 * tier;

                for p in 0..(tier as usize) {
                    let stat_draw = inp.draws[3 + 2 * p];
                    let amt_draw = inp.draws[3 + 2 * p + 1];
                    let idx = (stat_draw * (width as f64)).floor() as usize;
                    let key = pool[idx];
                    let value = roll_amount(key, amt_draw, &inp.base);
                    totals[(key - 1) as usize] += value;
                }
            } else {
                initial_draws = 1;
                total_draws = 1;
            }
        }

        *out = OutputRow {
            tier,
            is_crit,
            crit_chance,
            rare_chance,
            epic_chance,
            init_key,
            init_amount,
            initial_draws,
            total_draws,
            slot_count: tier,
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
        let mut row_sum = u64::from(row.tier)
            + u64::from(row.is_crit)
            + fold_f64(row.crit_chance)
            + fold_f64(row.rare_chance)
            + fold_f64(row.epic_chance)
            + u64::from(row.init_key)
            + fold_f64(row.init_amount)
            + u64::from(row.initial_draws)
            + u64::from(row.total_draws)
            + u64::from(row.slot_count);
        for &t in &row.totals {
            row_sum += fold_f64(t);
        }
        sum += row_sum;
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("chain.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.tier,
                row.is_crit,
                row.crit_chance.to_bits(),
                row.rare_chance.to_bits(),
                row.epic_chance.to_bits(),
                row.init_key,
                row.init_amount.to_bits(),
                row.initial_draws,
                row.total_draws,
                row.slot_count,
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
