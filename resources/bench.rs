//! Safe Rust benchmark worker for HP, stamina, and mana rest.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 362_994;

const U32_BOUNDS: [(u32, u32); 5] = [
    (0, 2),         // kind
    (0, 100),       // level
    (1, 1_000_000), // maximum
    (0, 1_000_000), // current
    (0, 95_042),    // turns
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    kind: u32,
    level: u32,
    maximum: u32,
    current: u32,
    turns: u32,
}

#[derive(Clone, Copy)]
struct OutputRow {
    used: u32,
    credit: f64,
    restored: f64,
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

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("rest.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        row.kind = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.level = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.maximum = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.current = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.turns = parse_u32_bounded(&data, &mut at, b'\n', 4);
        assert!(row.current <= row.maximum, "Current exceeds maximum");
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let level_f = f64::from(inp.level);
        let rate = match inp.kind {
            0 => 2.0 + level_f * 0.2,
            1 => 5.0 + level_f * 0.3,
            _ => 3.0 + level_f * 0.2,
        };

        let maximum_f = f64::from(inp.maximum);
        let current_f = f64::from(inp.current);
        let turns_f = f64::from(inp.turns);

        let needed = maximum_f - current_f;
        let max_heal_amount = rate * turns_f;
        let capped = needed.min(max_heal_amount);
        let actual_heal_amount = if inp.kind == 0 {
            capped
        } else {
            capped.floor()
        };

        let turns_used = (actual_heal_amount / rate).ceil() as u32;
        let min_turns = if inp.turns > 0 { 1 } else { 0 };
        let used = turns_used.max(min_turns);
        let restored = (current_f + actual_heal_amount).min(maximum_f);

        *out = OutputRow {
            used,
            credit: actual_heal_amount,
            restored,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let credit_bits = row.credit.to_bits();
        let restored_bits = row.restored.to_bits();
        let credit_xor = (credit_bits >> 32) ^ (credit_bits & 0xffff_ffff);
        let restored_xor = (restored_bits >> 32) ^ (restored_bits & 0xffff_ffff);
        sum += u64::from(row.used) + credit_xor + restored_xor;
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("rest.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}",
                i + 1,
                row.used,
                row.credit.to_bits(),
                row.restored.to_bits()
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
            used: 1,
            credit: -1.0,
            restored: -1.0,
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
