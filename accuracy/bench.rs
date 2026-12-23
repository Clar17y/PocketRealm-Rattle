//! Safe Rust benchmark worker for the bounded hit projection.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 200_000;
const MAX_SCORE: f64 = 1_000_000.0;
const MAX_ROLL: f64 = 2.0;

const MIN_CHANCE: [f64; 4] = [0.10, 0.25, 0.20, 0.35];
const MAX_CHANCE: [f64; 4] = [0.95, 0.95, 0.95, 0.98];
const BIAS: [f64; 4] = [5.0, 3.0, 3.0, 4.0];
const EXPONENT: [f64; 4] = [2.4, 1.5, 1.8, 1.35];

#[derive(Clone, Copy, Default)]
struct InputRow {
    mode: u8,
    hit: f64,
    avoid: f64,
    roll: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    safe_hit: f64,
    safe_avoid: f64,
    clamped_roll: f64,
    did_hit: u32,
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

fn parse_f64_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: f64, max: f64) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    let val = f64::from_bits(bits);
    assert!(
        val.is_finite() && val >= min && val <= max,
        "Float out of bounds: {val}"
    );
    val
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("hit.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let mode = parse_u64(&data, &mut at, b'\t');
        assert!(mode <= 3, "Mode out of bounds: {mode}");
        row.mode = mode as u8;

        row.hit = parse_f64_bounded(&data, &mut at, b'\t', -MAX_SCORE, MAX_SCORE);
        row.avoid = parse_f64_bounded(&data, &mut at, b'\t', -MAX_SCORE, MAX_SCORE);
        row.roll = parse_f64_bounded(&data, &mut at, b'\n', -MAX_ROLL, MAX_ROLL);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let m = usize::from(inp.mode);
        let safe_hit = if inp.hit >= 1.0 { inp.hit } else { 1.0 };
        let safe_avoid = if inp.avoid > 0.0 { inp.avoid } else { 0.0 };
        let clamped_roll = if inp.roll <= 0.0 {
            0.0
        } else if inp.roll >= 1.0 {
            1.0
        } else {
            inp.roll
        };

        let ratio = (safe_avoid + BIAS[m]) / safe_hit;
        let power = ratio.powf(EXPONENT[m]);
        let normalized = 1.0 / (1.0 + power);
        let max_clamped = if normalized < MAX_CHANCE[m] {
            normalized
        } else {
            MAX_CHANCE[m]
        };
        let hit_chance = if max_clamped > MIN_CHANCE[m] {
            max_clamped
        } else {
            MIN_CHANCE[m]
        };
        let did_hit = if clamped_roll < hit_chance { 1 } else { 0 };

        *out = OutputRow {
            safe_hit,
            safe_avoid,
            clamped_roll,
            did_hit,
        };
    }
}

fn fold_f64(v: f64) -> u64 {
    let bits = v.to_bits();
    (bits >> 32) ^ (bits & 0xffff_ffff)
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += fold_f64(row.safe_hit)
            + fold_f64(row.safe_avoid)
            + fold_f64(row.clamped_roll)
            + u64::from(row.did_hit);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("hit.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.safe_hit.to_bits(),
                row.safe_avoid.to_bits(),
                row.clamped_roll.to_bits(),
                row.did_hit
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
    let mut outputs = vec![
        OutputRow {
            safe_hit: -1.0,
            safe_avoid: -1.0,
            clamped_roll: -1.0,
            did_hit: u32::MAX,
        };
        ROWS
    ];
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
