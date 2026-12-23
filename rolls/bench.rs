//! Safe Rust benchmark worker for paired gathering and crafting rolls.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 240_000;
const MAX_DRAW_BITS: u64 = 4_607_182_418_800_017_407;

const U32_BOUNDS: [(u32, u32); 5] = [
    (0, 100),       // skill
    (0, 100),       // need
    (0, 1_000_000), // luck
    (0, 1),         // champion
    (0, 1),         // eligible
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    skill: u32,
    need: u32,
    luck: u32,
    champion: u32,
    eligible: u32,
    draw: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    gem_chance: f64,
    gem_win: u32,
    pre_crit: f64,
    pre_rare: f64,
    pre_epic: f64,
    final_crit: f64,
    final_rare: f64,
    final_epic: f64,
    tier: u32,
    success: u32,
    initial: u32,
    draws: u32,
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
    assert!(val >= min && val <= max, "Field {field} out of bounds: {val}");
    val
}

fn parse_draw_bits(data: &[u8], at: &mut usize, delimiter: u8) -> f64 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("Integer overflow in TSV");
        assert!(n <= MAX_DRAW_BITS, "drawBits out of bounds: {n}");
        *at += 1;
    }
    assert!(
        *at > start && *at < data.len() && data[*at] == delimiter,
        "Malformed TSV"
    );
    *at += 1;
    f64::from_bits(n)
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("roll.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        row.skill = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.need = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.luck = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.champion = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.eligible = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.draw = parse_draw_bits(&data, &mut at, b'\n');
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn clamp_chance(val: f64, low: f64, high: f64) -> f64 {
    val.min(high).max(low)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let factor = if inp.champion != 0 { 1.1_f64 } else { 1.0_f64 };
        let luck_f = f64::from(inp.luck);

        let gem_delta = f64::from(inp.skill.saturating_sub(inp.need));
        let gem_raw = (0.03_f64 + gem_delta * 0.005_f64) + luck_f * 0.003_f64;
        let gem_chance = (gem_raw * factor).min(0.25_f64);
        let gem_win = u32::from(inp.draw < gem_chance);

        let delta = f64::from(inp.skill) - f64::from(inp.need);
        let pre_crit = clamp_chance((0.05_f64 + delta * 0.01_f64) + luck_f * 0.002_f64, 0.01, 0.5);
        let pre_rare = clamp_chance((0.005_f64 + delta * 0.001_f64) + luck_f * 0.0005_f64, 0.0, 0.04);
        let pre_epic = clamp_chance((0.0005_f64 + delta * 0.0001_f64) + luck_f * 0.00005_f64, 0.0, 0.004);

        let final_crit = clamp_chance(pre_crit * factor, 0.01, 0.5);
        let final_rare = clamp_chance(pre_rare * factor, 0.0, 0.04);
        let final_epic = clamp_chance(pre_epic * factor, 0.0, 0.004);

        let tier = if inp.eligible != 0 && inp.draw < final_crit {
            if inp.draw < final_epic {
                3
            } else if inp.draw < final_rare {
                2
            } else {
                1
            }
        } else {
            0
        };
        let success = u32::from(tier > 0);
        let initial = inp.eligible + 2 * success;
        let draws = initial + 2 * tier;

        *out = OutputRow {
            gem_chance,
            gem_win,
            pre_crit,
            pre_rare,
            pre_epic,
            final_crit,
            final_rare,
            final_epic,
            tier,
            success,
            initial,
            draws,
        };
    }
}

#[inline]
fn xor_bits(val: f64) -> u64 {
    let bits = val.to_bits();
    (bits >> 32) ^ (bits & 0xffff_ffff)
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += xor_bits(row.gem_chance)
            + u64::from(row.gem_win)
            + xor_bits(row.pre_crit)
            + xor_bits(row.pre_rare)
            + xor_bits(row.pre_epic)
            + xor_bits(row.final_crit)
            + xor_bits(row.final_rare)
            + xor_bits(row.final_epic)
            + u64::from(row.tier)
            + u64::from(row.success)
            + u64::from(row.initial)
            + u64::from(row.draws);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("roll.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.gem_chance.to_bits(),
                row.gem_win,
                row.pre_crit.to_bits(),
                row.pre_rare.to_bits(),
                row.pre_epic.to_bits(),
                row.final_crit.to_bits(),
                row.final_rare.to_bits(),
                row.final_epic.to_bits(),
                row.tier,
                row.success,
                row.initial,
                row.draws,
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
            gem_chance: -1.0,
            gem_win: 1,
            pre_crit: -1.0,
            pre_rare: -1.0,
            pre_epic: -1.0,
            final_crit: -1.0,
            final_rare: -1.0,
            final_epic: -1.0,
            tier: 1,
            success: 1,
            initial: 1,
            draws: 1,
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
