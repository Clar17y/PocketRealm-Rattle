//! Safe Rust benchmark worker for uncapped signed millisecond accrual.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 200_000;
const MAX_ELAPSED: u64 = 31_536_000_999;

#[derive(Clone, Copy, Default)]
struct InputRow {
    backward: u8,
    elapsed: u64,
    carry: u8,
    rate: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    positive_whole: u64,
    negative_whole_magnitude: u64,
    progress: u64,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            positive_whole: u64::MAX,
            negative_whole_magnitude: u64::MAX,
            progress: u64::MAX,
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

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("time.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let backward = parse_u64(&data, &mut at, b'\t');
        assert!(backward <= 1, "Backward out of bounds: {backward}");

        let elapsed = parse_u64(&data, &mut at, b'\t');
        assert!(elapsed <= MAX_ELAPSED, "Elapsed out of bounds: {elapsed}");

        let carry = parse_u64(&data, &mut at, b'\t');
        assert!(carry <= 99, "Carry out of bounds: {carry}");

        let rate_bits = parse_u64(&data, &mut at, b'\n');
        let rate = f64::from_bits(rate_bits);
        assert!(
            rate.is_finite() && rate >= 0.0 && rate <= 1000.0,
            "Rate out of bounds: {rate}"
        );

        row.backward = backward as u8;
        row.elapsed = elapsed;
        row.carry = carry as u8;
        row.rate = rate;
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let ticks: i64 = if inp.backward != 0 {
            -(((inp.elapsed + 999) / 1000) as i64)
        } else {
            (inp.elapsed / 1000) as i64
        };
        let rounded_rate = (inp.rate * 100.0).round() as i64;
        let hundredths = i64::from(inp.carry) + ticks * rounded_rate;
        let whole = hundredths.div_euclid(100);
        let progress = hundredths.rem_euclid(100) as u64;

        *out = OutputRow {
            positive_whole: if whole > 0 { whole as u64 } else { 0 },
            negative_whole_magnitude: if whole < 0 { (-whole) as u64 } else { 0 },
            progress,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += row.positive_whole + row.negative_whole_magnitude + row.progress;
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("time.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}",
                i + 1,
                row.positive_whole,
                row.negative_whole_magnitude,
                row.progress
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
