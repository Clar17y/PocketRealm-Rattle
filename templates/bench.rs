//! Safe Rust benchmark worker for mob spell action definitions.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 60_000;
const MAX_U32_INPUT: u32 = 1_000_000;

#[derive(Clone, Copy, Default)]
struct InputRow {
    damage: u32,
    has_heal: u32,
    heal: u32,
    effects_code: u32,
    stat: u32,
    modifier: f64,
    duration: u32,
}

#[derive(Clone, Copy)]
struct OutputRow {
    kind: u32,
    offensive: u32,
    has_multiplier: u32,
    multiplier: u32,
    has_heal: u32,
    heal: u32,
    channel: u32,
    has_effect: u32,
    stat: u32,
    modifier: f64,
    duration: u32,
    debuff: u32,
    magic: u32,
    stamina: u32,
    mana: u32,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            kind: u32::MAX,
            offensive: u32::MAX,
            has_multiplier: u32::MAX,
            multiplier: u32::MAX,
            has_heal: u32::MAX,
            heal: u32::MAX,
            channel: u32::MAX,
            has_effect: u32::MAX,
            stat: u32::MAX,
            modifier: f64::from_bits(u64::MAX),
            duration: u32::MAX,
            debuff: u32::MAX,
            magic: u32::MAX,
            stamina: u32::MAX,
            mana: u32::MAX,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, max: u32) -> u32 {
    let raw = parse_u64(data, at, delimiter);
    assert!(raw <= u64::from(max), "Field out of bounds: {raw}");
    raw as u32
}

fn parse_f64_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: f64, max: f64) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    let val = f64::from_bits(bits);
    assert!(
        val.is_finite() && val >= min && val <= max,
        "Float field out of bounds: {val}"
    );
    val
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("definition.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.damage = parse_u32_bounded(&data, &mut at, b'\t', MAX_U32_INPUT);
        row.has_heal = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.heal = parse_u32_bounded(&data, &mut at, b'\t', MAX_U32_INPUT);
        row.effects_code = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.stat = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.modifier = parse_f64_bounded(&data, &mut at, b'\t', -1_000_000.0, 1_000_000.0);
        row.duration = parse_u32_bounded(&data, &mut at, b'\n', MAX_U32_INPUT);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let has_damage = u32::from(inp.damage != 0);
        let nonzero_heal = u32::from(inp.has_heal != 0 && inp.heal != 0);
        let kind = if has_damage != 0 {
            2
        } else if nonzero_heal != 0 {
            1
        } else {
            0
        };
        let channel = u32::from(nonzero_heal != 0 || (inp.effects_code != 0 && has_damage == 0));
        let has_effect = u32::from(inp.effects_code == 2);

        *out = OutputRow {
            kind,
            offensive: has_damage,
            has_multiplier: has_damage,
            multiplier: has_damage,
            has_heal: inp.has_heal,
            heal: if inp.has_heal != 0 { inp.heal } else { 0 },
            channel,
            has_effect,
            stat: if has_effect != 0 { inp.stat } else { 0 },
            modifier: if has_effect != 0 { inp.modifier } else { 0.0 },
            duration: if has_effect != 0 { inp.duration } else { 0 },
            debuff: u32::from(has_effect != 0 && inp.modifier < 0.0),
            magic: 1,
            stamina: 0,
            mana: 0,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let mod_bits = row.modifier.to_bits();
        let mod_xor = (mod_bits >> 32) ^ (mod_bits & 0xffff_ffff);
        sum += u64::from(row.kind)
            + u64::from(row.offensive)
            + u64::from(row.has_multiplier)
            + u64::from(row.multiplier)
            + u64::from(row.has_heal)
            + u64::from(row.heal)
            + u64::from(row.channel)
            + u64::from(row.has_effect)
            + u64::from(row.stat)
            + mod_xor
            + u64::from(row.duration)
            + u64::from(row.debuff)
            + u64::from(row.magic)
            + u64::from(row.stamina)
            + u64::from(row.mana);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("definition.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.kind,
                row.offensive,
                row.has_multiplier,
                row.multiplier,
                row.has_heal,
                row.heal,
                row.channel,
                row.has_effect,
                row.stat,
                row.modifier.to_bits(),
                row.duration,
                row.debuff,
                row.magic,
                row.stamina,
                row.mana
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
