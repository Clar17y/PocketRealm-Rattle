use std::fs::{self, File};
use std::io::{self, BufRead, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 1_000_000;
type Input = [u64; 5];
type Output = [i32; 4];

fn parse() -> io::Result<Vec<Input>> {
    let data = fs::read("inputs.tsv")?;
    let mut bytes = data.iter().copied();
    let mut integer = |delimiter: u8| {
        let first = bytes.next().expect("missing field");
        assert!(first.is_ascii_digit(), "expected unsigned integer");
        let mut n = u64::from(first - b'0');
        loop {
            let byte = bytes.next().expect("missing delimiter");
            if byte == delimiter {
                return n;
            }
            assert!(byte.is_ascii_digit(), "malformed TSV");
            n = n * 10 + u64::from(byte - b'0');
            // Bound every prefix by the largest legal field to prevent overflow.
            assert!(n <= 31_536_000_999, "field out of range");
        }
    };
    let mut input = Vec::with_capacity(ROWS);
    for id in 1..=ROWS {
        assert_eq!(integer(b'\t'), id as u64, "invalid row ID");
        let stored = integer(b'\t');
        let carry = integer(b'\t');
        let ms = integer(b'\t');
        let speed = integer(b'\t');
        let cap = integer(b'\t');
        let cost = integer(b'\n');
        assert!(
            stored <= 95041
                && carry <= 99
                && matches!((speed, cap), (100, 64800) | (110, 95040))
                && (1..=95042).contains(&cost),
            "invalid input at row {id}"
        );
        input.push([stored, carry, ms, speed, cost]);
    }
    assert!(bytes.next().is_none(), "unexpected trailing data");
    Ok(input)
}

fn evaluate<const RATE: u64, const CAP: u64>([stored, carry, ms, _, cost]: Input) -> Output {
    let limit = CAP * 100;
    let credited = (stored * 100 + carry + (ms / 1000) * RATE).min(limit);
    let whole = credited / 100;
    let wait = if credited == limit {
        -1
    } else {
        (((limit - credited).div_ceil(RATE)) * 1000) as i32
    };
    let remaining = if cost <= whole { (whole - cost) as i32 } else { -1 };
    [whole as i32, (credited % 100) as i32, wait, remaining]
}

fn batch(input: &[Input], output: &mut [Output]) {
    for (&row, result) in input.iter().zip(output) {
        *result = if row[3] == 100 {
            evaluate::<100, 64800>(row)
        } else {
            evaluate::<110, 95040>(row)
        };
    }
}

fn checksum(output: &[Output]) -> i64 {
    output.iter().flatten().map(|&n| i64::from(n) + 1).sum()
}

fn dump(output: &[Output]) -> io::Result<()> {
    let mut file = BufWriter::with_capacity(65536, File::create("regen.rust.tsv")?);
    for (i, [whole, fraction, wait, remaining]) in output.iter().enumerate() {
        writeln!(file, "{}\t{whole}\t{fraction}\t{wait}\t{remaining}", i + 1)?;
    }
    file.flush()
}

fn main() -> io::Result<()> {
    let mut stdout = io::stdout().lock();
    writeln!(stdout, "START")?;
    stdout.flush()?;
    let start = Instant::now();
    let input = parse()?;
    let parse_ns = start.elapsed().as_nanos();
    let mut output = vec![[-1; 4]; ROWS];
    writeln!(stdout, "READY {parse_ns}")?;
    stdout.flush()?;
    for command in io::stdin().lock().lines() {
        match command?.as_str() {
            "QUIT" => break,
            "RUN" => {
                let before = Instant::now();
                batch(&input, &mut output);
                let elapsed = before.elapsed().as_nanos();
                writeln!(stdout, "RESULT {elapsed} {}", checksum(&output))?;
            }
            "DUMP" => {
                dump(&output)?;
                writeln!(stdout, "DUMPED")?;
            }
            _ => panic!("unexpected command"),
        }
        stdout.flush()?;
    }
    Ok(())
}
