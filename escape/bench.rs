//! Safe Rust benchmark worker for PvE player defeat outcomes and debit traces.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 200_000;
const MAX_DRAW_BITS: u64 = 4_607_182_418_800_017_407;

const U32_BOUNDS: [(u32, u32); 4] = [
    (0, 1_000_000),     // evasion
    (0, 1_000_000),     // level
    (1, 1_000_000),     // max_hp
    (0, 2_147_483_647), // gold
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    evasion: u32,
    level: u32,
    max_hp: u32,
    gold: u32,
    roll: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    chance: f64,
    outcome: u32,
    hp: u32,
    cost: u32,
    lost: u32,
    remaining: u32,
    trace: u32,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, field: usize) -> u32 {
    let raw = parse_u64(data, at, delimiter);
    let (min, max) = U32_BOUNDS[field];
    assert!(
        raw >= u64::from(min) && raw <= u64::from(max),
        "Field {field} out of bounds: {raw}"
    );
    raw as u32
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("defeat.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.evasion = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.level = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.max_hp = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.gold = parse_u32_bounded(&data, &mut at, b'\t', 3);

        let draw_bits = parse_u64(&data, &mut at, b'\n');
        assert!(draw_bits <= MAX_DRAW_BITS, "Draw bits out of bounds: {draw_bits}");
        row.roll = f64::from_bits(draw_bits);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let level_diff = f64::from(inp.evasion) - f64::from(inp.level);
        let raw_chance = 0.5 + level_diff * 0.03;
        let chance = raw_chance.min(0.95).max(0.05);

        let (outcome, hp, cost, gold_loss_percent) = if inp.roll >= chance {
            (0u32, 0u32, inp.max_hp, 0.3)
        } else {
            let normalized_roll = inp.roll / chance;
            if normalized_roll >= 0.8 {
                let hp = (f64::from(inp.max_hp) * 0.15).floor().max(1.0) as u32;
                (2u32, hp, 0u32, 0.05)
            } else {
                (1u32, 1u32, 0u32, 0.15)
            }
        };

        let lost = (f64::from(inp.gold) * gold_loss_percent).floor() as u32;
        let remaining = inp.gold - lost;
        let trace = (if lost > 0 { 123 } else { 12 })
            * (if outcome == 0 { 1000 } else { 10 })
            + (if outcome == 0 { 567 } else { 4 });

        *out = OutputRow {
            chance,
            outcome,
            hp,
            cost,
            lost,
            remaining,
            trace,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let chance_bits = row.chance.to_bits();
        let chance_xor = (chance_bits >> 32) ^ (chance_bits & 0xffff_ffff);
        sum += chance_xor
            + u64::from(row.outcome)
            + u64::from(row.hp)
            + u64::from(row.cost)
            + u64::from(row.lost)
            + u64::from(row.remaining)
            + u64::from(row.trace);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("defeat.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.chance.to_bits(),
                row.outcome,
                row.hp,
                row.cost,
                row.lost,
                row.remaining,
                row.trace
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
            chance: -1.0,
            outcome: 1,
            hp: 1,
            cost: 1,
            lost: 1,
            remaining: 1,
            trace: 1,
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
