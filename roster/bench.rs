//! Safe Rust benchmark worker for stable tier filtering and travel selection.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 50_000;
const MAX_TIERS: usize = 64;
const MAX_MOBS: usize = 4096;
const MAX_TIER_KEY: u64 = 1_000_000;

#[derive(Clone, Copy, Default)]
struct InputRow {
    progress: f64,
    draw: f64,
    tier_offset: usize,
    tier_count: u32,
    mob_offset: usize,
    mob_count: u32,
}

struct Inputs {
    rows: Vec<InputRow>,
    tier_keys: Vec<u32>,
    tier_thresholds: Vec<f64>,
    mob_tiers: Vec<u32>,
    mob_weights: Vec<f64>,
}

#[derive(Clone, Copy)]
struct OutputRow {
    top: u32,
    count: u32,
    total: f64,
    hit: u32,
    chosen: u32,
    used: u32,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            top: u32::MAX,
            count: u32::MAX,
            total: f64::from_bits(u64::MAX),
            hit: u32::MAX,
            chosen: u32::MAX,
            used: u32::MAX,
        }
    }
}

struct Outputs {
    rows: Vec<OutputRow>,
    pair_indices: Vec<u32>,
    pair_weights: Vec<f64>,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: u64, max: u64) -> u32 {
    let val = parse_u64(data, at, delimiter);
    assert!(val >= min && val <= max, "Integer out of bounds: {val}");
    val as u32
}

fn parse_mob_count(data: &[u8], at: &mut usize) -> u32 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("Integer overflow in TSV");
        *at += 1;
    }
    assert!(n <= MAX_MOBS as u64, "Mob count out of bounds: {n}");
    let delimiter = if n == 0 { b'\n' } else { b'\t' };
    assert!(
        *at > start && *at < data.len() && data[*at] == delimiter,
        "Malformed TSV"
    );
    *at += 1;
    n as u32
}

fn parse_f64_bounded(
    data: &[u8],
    at: &mut usize,
    delimiter: u8,
    min: f64,
    max: f64,
    strict_max: bool,
) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    let val = f64::from_bits(bits);
    assert!(
        val.is_finite() && val >= min && if strict_max { val < max } else { val <= max },
        "Float out of bounds: {val}"
    );
    val
}

fn load() -> io::Result<Inputs> {
    let data = fs::read("trip.in")?;
    let mut rows = vec![InputRow::default(); ROWS];
    let mut tier_keys = Vec::with_capacity(ROWS * 8);
    let mut tier_thresholds = Vec::with_capacity(ROWS * 8);
    let mut mob_tiers = Vec::with_capacity(1 << 20);
    let mut mob_weights = Vec::with_capacity(1 << 20);
    let mut seen_keys = [0u32; MAX_TIERS];
    let mut at = 0usize;

    for (i, row) in rows.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.progress = parse_f64_bounded(&data, &mut at, b'\t', -100.0, 200.0, false);
        row.draw = parse_f64_bounded(&data, &mut at, b'\t', 0.0, 1.0, true);

        let t_count = parse_u32_bounded(&data, &mut at, b'\t', 0, MAX_TIERS as u64);
        row.tier_count = t_count;
        row.tier_offset = tier_keys.len();

        for t in 0..(t_count as usize) {
            let key = parse_u32_bounded(&data, &mut at, b'\t', 1, MAX_TIER_KEY);
            assert!(!seen_keys[..t].contains(&key), "Duplicate tier key in row");
            seen_keys[t] = key;
            let threshold = parse_f64_bounded(&data, &mut at, b'\t', -100.0, 200.0, false);
            tier_keys.push(key);
            tier_thresholds.push(threshold);
        }

        let m_count = parse_mob_count(&data, &mut at);
        row.mob_count = m_count;
        row.mob_offset = mob_tiers.len();

        for j in 0..(m_count as usize) {
            let tier = parse_u32_bounded(&data, &mut at, b'\t', 1, MAX_TIER_KEY);
            let delim = if j + 1 == m_count as usize {
                b'\n'
            } else {
                b'\t'
            };
            let weight = parse_f64_bounded(&data, &mut at, delim, -1_000_000.0, 1_000_000.0, false);
            mob_tiers.push(tier);
            mob_weights.push(weight);
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(Inputs {
        rows,
        tier_keys,
        tier_thresholds,
        mob_tiers,
        mob_weights,
    })
}

fn run(inputs: &Inputs, outputs: &mut Outputs) {
    let mut unlocked = [0u32; MAX_TIERS];

    for (row, out) in inputs.rows.iter().zip(outputs.rows.iter_mut()) {
        let t_start = row.tier_offset;
        let t_end = t_start + row.tier_count as usize;

        let mut top = 0u32;
        let mut unlocked_count = 0usize;
        for t in t_start..t_end {
            if inputs.tier_thresholds[t] <= row.progress {
                let key = inputs.tier_keys[t];
                unlocked[unlocked_count] = key;
                unlocked_count += 1;
                if key > top {
                    top = key;
                }
            }
        }

        let m_start = row.mob_offset;
        let m_count = row.mob_count as usize;
        let mut n = 0usize;
        let mut has_other_tier = false;

        if unlocked_count > 0 && m_count > 0 {
            let unlocked_slice = &unlocked[..unlocked_count];
            for j in 0..m_count {
                let tier = inputs.mob_tiers[m_start + j];
                if unlocked_slice.contains(&tier) {
                    if tier != top {
                        has_other_tier = true;
                    }
                    outputs.pair_indices[m_start + n] = (j + 1) as u32;
                    outputs.pair_weights[m_start + n] = inputs.mob_weights[m_start + j];
                    n += 1;
                }
            }
        }

        let mut total = 0.0f64;
        if n > 0 {
            if has_other_tier {
                for j in 0..n {
                    let orig_idx = outputs.pair_indices[m_start + j] as usize - 1;
                    if inputs.mob_tiers[m_start + orig_idx] == top {
                        outputs.pair_weights[m_start + j] *= 2.0;
                    }
                }
            }
            for j in 0..n {
                let w = outputs.pair_weights[m_start + j];
                total += if w > 0.0 { w } else { 0.0 };
            }
        }

        let mut hit = 0u32;
        let mut used = 0u32;
        if total > 0.0 {
            used = 1;
            let mut remaining = row.draw * total;
            hit = n as u32;
            for j in 0..n {
                let w = outputs.pair_weights[m_start + j];
                remaining -= if w > 0.0 { w } else { 0.0 };
                if remaining <= 0.0 {
                    hit = (j + 1) as u32;
                    break;
                }
            }
        }

        let chosen = if hit != 0 {
            outputs.pair_indices[m_start + (hit as usize) - 1]
        } else if n > 0 {
            outputs.pair_indices[m_start]
        } else {
            0
        };

        *out = OutputRow {
            top,
            count: n as u32,
            total,
            hit,
            chosen,
            used,
        };
    }
}

#[inline]
fn pack_f64(val: f64) -> u64 {
    let bits = val.to_bits();
    (bits >> 32) ^ (bits & 0xffff_ffff)
}

fn checksum(inputs: &Inputs, outputs: &Outputs) -> u64 {
    let mut sum = 0u64;
    for (inp, out) in inputs.rows.iter().zip(outputs.rows.iter()) {
        let n = out.count as usize;
        sum += u64::from(out.top)
            + u64::from(out.count)
            + pack_f64(out.total)
            + u64::from(out.hit)
            + u64::from(out.chosen)
            + u64::from(out.used);
        let base = inp.mob_offset;
        for j in 0..n {
            let idx = base + j;
            sum += u64::from(outputs.pair_indices[idx]) + pack_f64(outputs.pair_weights[idx]);
        }
    }
    sum
}

fn dump(inputs: &Inputs, outputs: &Outputs) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("trip.rust.tsv")?);
        for (i, (inp, row)) in inputs.rows.iter().zip(outputs.rows.iter()).enumerate() {
            let n = row.count as usize;
            write!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.top,
                row.count,
                row.total.to_bits(),
                row.hit,
                row.chosen,
                row.used
            )?;
            let base = inp.mob_offset;
            for j in 0..n {
                let idx = base + j;
                write!(
                    out,
                    "\t{}\t{}",
                    outputs.pair_indices[idx],
                    outputs.pair_weights[idx].to_bits()
                )?;
            }
            writeln!(out)?;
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
    let total_mobs = inputs.mob_tiers.len();
    let mut outputs = Outputs {
        rows: vec![OutputRow::sentinel(); ROWS],
        pair_indices: vec![u32::MAX; total_mobs],
        pair_weights: vec![f64::from_bits(u64::MAX); total_mobs],
    };
    println!("READY {}", parse_ns);
    io::stdout().flush()?;

    for command in io::stdin().lines() {
        let command = command?;
        match command.as_str() {
            "RUN" => {
                let begin = Instant::now();
                run(&inputs, &mut outputs);
                let elapsed_ns = begin.elapsed().as_nanos();
                println!("RESULT {} {}", elapsed_ns, checksum(&inputs, &outputs));
            }
            "DUMP" => {
                dump(&inputs, &outputs)?;
                println!("DUMPED");
            }
            "QUIT" => break,
            _ => panic!("Unknown benchmark command"),
        }
        io::stdout().flush()?;
    }

    Ok(())
}
