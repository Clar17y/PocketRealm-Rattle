//! Safe Rust benchmark worker for resolved event-aware gathering batches.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 160_000;

#[derive(Clone, Copy, Default)]
struct InputRow {
    turns: u32,
    capacity: u32,
    per_action: f64,
    event: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    cost: u32,
    actions: u32,
    status: u32,
    spent: u64,
    unclamped: u32,
    raw: u32,
    quantity: u32,
    remaining: u32,
    excess: u32,
    depleted: u32,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            cost: u32::MAX,
            actions: u32::MAX,
            status: u32::MAX,
            spent: u64::MAX,
            unclamped: u32::MAX,
            raw: u32::MAX,
            quantity: u32::MAX,
            remaining: u32::MAX,
            excess: u32::MAX,
            depleted: u32::MAX,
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
        "Integer field out of bounds: {raw}"
    );
    raw as u32
}

fn parse_f64_bits_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: f64, max: f64) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    let val = f64::from_bits(bits);
    assert!(
        val.is_finite() && val >= min && val <= max,
        "Float field out of bounds: {val}"
    );
    val
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("gather.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.turns = parse_u32_bounded(&data, &mut at, b'\t', 0, 95_040);
        row.capacity = parse_u32_bounded(&data, &mut at, b'\t', 1, 1_000_000);
        row.per_action = parse_f64_bits_bounded(&data, &mut at, b'\t', 0.1, 100_000.0);
        row.event = parse_f64_bits_bounded(&data, &mut at, b'\n', 0.01, 16.0);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

// load() bounds both ratios. As in the verified kernel, conversions to
// unsigned integers truncate nonnegative values and the debit is wide.
fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let price = if inp.event < 1.0 {
            (30.0 / inp.event).ceil()
        } else {
            30.0
        };
        let cost = price as u32;
        let affordable = (f64::from(inp.turns) / price) as u32;
        let needed = (f64::from(inp.capacity) / inp.per_action).ceil() as u32;
        let actions = affordable.min(needed);
        let unclamped = if actions > 0 {
            ((f64::from(actions) * inp.per_action) as u32).max(1)
        } else {
            0
        };
        let raw = inp.capacity.min(unclamped);
        let quantity = if actions > 0 && inp.event > 1.0 {
            ((f64::from(raw) * inp.event) as u32).max(1)
        } else {
            raw
        };
        *out = OutputRow {
            cost,
            actions,
            status: u32::from(actions > 0),
            spent: u64::from(actions) * u64::from(cost),
            unclamped,
            raw,
            quantity,
            remaining: inp.capacity.saturating_sub(quantity),
            excess: quantity.saturating_sub(inp.capacity),
            depleted: u32::from(actions > 0 && quantity >= inp.capacity),
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        assert!(row.spent <= 95_040 && row.unclamped <= 316_800_000 && row.quantity <= 16_000_000);
        sum = sum
            .checked_add(
                u64::from(row.cost)
                    + u64::from(row.actions)
                    + u64::from(row.status)
                    + row.spent
                    + u64::from(row.unclamped)
                    + u64::from(row.raw)
                    + u64::from(row.quantity)
                    + u64::from(row.remaining)
                    + u64::from(row.excess)
                    + u64::from(row.depleted),
            )
            .expect("Checksum overflow");
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("gather.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.cost,
                row.actions,
                row.status,
                row.spent,
                row.unclamped,
                row.raw,
                row.quantity,
                row.remaining,
                row.excess,
                row.depleted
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
