//! Safe Rust benchmark worker for ordered weighted selection.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 100_000;

#[derive(Clone, Copy, Default)]
struct PickRow {
    count: u32,
    draw: f64,
    offset: usize,
}

#[derive(Clone, Copy)]
struct OutputRow {
    index: u32,
    used: u32,
}

struct Inputs {
    rows: Vec<PickRow>,
    weights: Vec<f64>,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, max: u64) -> u32 {
    let val = parse_u64(data, at, delimiter);
    assert!(val <= max, "Integer out of bounds: {val}");
    val as u32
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
    if val == 0.0 {
        0.0
    } else {
        val
    }
}

fn load() -> io::Result<Inputs> {
    let data = fs::read("pick.in")?;
    let mut rows = vec![PickRow::default(); ROWS];
    let mut weights = Vec::with_capacity(1 << 20);
    let mut at = 0usize;

    for (i, row) in rows.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let count = parse_u32_bounded(&data, &mut at, b'\t', u64::from(u32::MAX));
        row.count = count;
        row.draw = parse_f64_bounded(
            &data,
            &mut at,
            if count == 0 { b'\n' } else { b'\t' },
            0.0,
            1.0,
            true,
        );
        row.offset = weights.len();

        for j in 0..(count as usize) {
            let delim = if j + 1 == count as usize {
                b'\n'
            } else {
                b'\t'
            };
            weights.push(parse_f64_bounded(
                &data,
                &mut at,
                delim,
                -1_000_000.0,
                1_000_000.0,
                false,
            ));
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(Inputs { rows, weights })
}

fn run(inputs: &Inputs, outputs: &mut [OutputRow]) {
    for (row, out) in inputs.rows.iter().zip(outputs.iter_mut()) {
        let count = row.count as usize;
        let mut index = 0u32;
        let mut used = 0u32;
        if count > 0 {
            let slice = &inputs.weights[row.offset..row.offset + count];
            let mut total = 0.0f64;
            for &w in slice {
                total += if w > 0.0 { w } else { 0.0 };
            }
            if total > 0.0 {
                used = 1;
                let mut remaining = row.draw * total;
                index = row.count;
                for (j, &w) in slice.iter().enumerate() {
                    remaining -= if w > 0.0 { w } else { 0.0 };
                    if remaining <= 0.0 {
                        index = (j + 1) as u32;
                        break;
                    }
                }
            }
        }
        *out = OutputRow { index, used };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    outputs
        .iter()
        .map(|row| u64::from(row.index) + u64::from(row.used))
        .sum()
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("pick.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(out, "{}\t{}\t{}", i + 1, row.index, row.used)?;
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
            index: u32::MAX,
            used: u32::MAX,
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
