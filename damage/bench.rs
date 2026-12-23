//! Safe Rust benchmark worker for combat rolls and damage.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 200_000;
const MAX_U32_INPUT: u32 = 1_000_000;

#[derive(Clone, Copy, Default)]
struct InputRow {
    low: u32,
    high: u32,
    speed: u32,
    dodge: u32,
    evasion: u32,
    defence: f64,
    chance_bonus: f64,
    crit_damage_bonus: f64,
    draw_die: f64,
    draw_init: f64,
    draw_raw: f64,
    draw_crit: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    die: u32,
    initiative: u32,
    raw: u32,
    crit: u32,
    actual_multiplier: f64,
    reduction: f64,
    avoid: u32,
    normal: u32,
    damage: u32,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            die: u32::MAX,
            initiative: u32::MAX,
            raw: u32::MAX,
            crit: u32::MAX,
            actual_multiplier: f64::from_bits(u64::MAX),
            reduction: f64::from_bits(u64::MAX),
            avoid: u32::MAX,
            normal: u32::MAX,
            damage: u32::MAX,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8) -> u32 {
    let raw = parse_u64(data, at, delimiter);
    assert!(raw <= u64::from(MAX_U32_INPUT), "Field out of bounds: {raw}");
    raw as u32
}

fn parse_f64_bounded(
    data: &[u8],
    at: &mut usize,
    delimiter: u8,
    min: f64,
    max: f64,
    max_inclusive: bool,
) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    let val = f64::from_bits(bits);
    assert!(
        val.is_finite() && val >= min && if max_inclusive { val <= max } else { val < max },
        "Float field out of bounds: {val}"
    );
    val
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("strike.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.low = parse_u32_bounded(&data, &mut at, b'\t');
        row.high = parse_u32_bounded(&data, &mut at, b'\t');
        assert!(row.low <= row.high, "low exceeds high");
        row.speed = parse_u32_bounded(&data, &mut at, b'\t');
        row.dodge = parse_u32_bounded(&data, &mut at, b'\t');
        row.evasion = parse_u32_bounded(&data, &mut at, b'\t');

        row.defence = parse_f64_bounded(&data, &mut at, b'\t', -1_000_000.0, 1_000_000.0, true);
        row.chance_bonus = parse_f64_bounded(&data, &mut at, b'\t', -10.0, 10.0, true);
        row.crit_damage_bonus = parse_f64_bounded(&data, &mut at, b'\t', -10.0, 10.0, true);
        row.draw_die = parse_f64_bounded(&data, &mut at, b'\t', 0.0, 1.0, false);
        row.draw_init = parse_f64_bounded(&data, &mut at, b'\t', 0.0, 1.0, false);
        row.draw_raw = parse_f64_bounded(&data, &mut at, b'\t', 0.0, 1.0, false);
        row.draw_crit = parse_f64_bounded(&data, &mut at, b'\n', 0.0, 1.0, false);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let die = (inp.draw_die * 20.0_f64).floor() as u32 + 1;
        let initiative = (inp.draw_init * 20.0_f64).floor() as u32 + 1 + inp.speed;
        let raw = (inp.draw_raw * f64::from(inp.high - inp.low + 1)).floor() as u32 + inp.low;

        let crit_chance = (0.05_f64 + inp.chance_bonus).clamp(0.0_f64, 1.0_f64);
        let crit = if inp.draw_crit < crit_chance { 1u32 } else { 0u32 };

        let actual_multiplier = if crit != 0 {
            (1.5_f64 + inp.crit_damage_bonus).max(0.0_f64)
        } else {
            1.0_f64
        };
        let crit_raw = if crit != 0 {
            (f64::from(raw) * actual_multiplier).floor()
        } else {
            f64::from(raw)
        };

        let safe_defence = if inp.defence > 0.0_f64 {
            inp.defence
        } else {
            0.0_f64
        };
        let reduction = safe_defence / (safe_defence + 100.0_f64);
        let one_minus_reduction = 1.0_f64 - reduction;

        let avoid = inp.dodge + inp.evasion;
        let normal = ((f64::from(raw) * one_minus_reduction).floor() as u32).max(1);
        let damage = ((crit_raw * one_minus_reduction).floor() as u32).max(1);

        *out = OutputRow {
            die,
            initiative,
            raw,
            crit,
            actual_multiplier,
            reduction,
            avoid,
            normal,
            damage,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let mult_bits = row.actual_multiplier.to_bits();
        let red_bits = row.reduction.to_bits();
        let mult_xor = (mult_bits >> 32) ^ (mult_bits & 0xffff_ffff);
        let red_xor = (red_bits >> 32) ^ (red_bits & 0xffff_ffff);
        sum += u64::from(row.die)
            + u64::from(row.initiative)
            + u64::from(row.raw)
            + u64::from(row.crit)
            + mult_xor
            + red_xor
            + u64::from(row.avoid)
            + u64::from(row.normal)
            + u64::from(row.damage);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("strike.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.die,
                row.initiative,
                row.raw,
                row.crit,
                row.actual_multiplier.to_bits(),
                row.reduction.to_bits(),
                row.avoid,
                row.normal,
                row.damage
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
