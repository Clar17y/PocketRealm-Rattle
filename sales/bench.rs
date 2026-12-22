//! Safe Rust benchmark worker for the bounded sale transition.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 181_926;
const INT_MAX: u64 = 2_147_483_647;
const MAX_GOLD: u64 = 1_000_000_000_000_000;

const U32_BOUNDS: [(u32, u32); 11] = [
    (0, 1),         // owned
    (0, 1),         // equipped
    (0, 1),         // stashed
    (0, 1),         // bound
    (0, 1_000_000), // base
    (0, 4),         // rank
    (0, 65_536),    // current
    (0, 65_535),    // maximum
    (1, 1_000_000), // stock
    (0, 1_000_001), // quantity
    (0, 1),         // whole
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    owned: u32,
    equipped: u32,
    stashed: u32,
    bound: u32,
    base: u32,
    rank: u32,
    current: u32,
    maximum: u32,
    stock: u32,
    quantity: u32,
    whole: u32,
    gold: u64,
}

#[derive(Clone, Copy, Default)]
struct OutputRow {
    status: u32,
    sold: u32,
    remaining: u32,
    earned: u64,
    gold_after: u64,
    action: u32,
    fits: u32,
}

fn parse_u64(data: &[u8], at: &mut usize, delimiter: u8) -> u64 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add((data[*at] - b'0') as u64))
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
    let data = fs::read("sale.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.owned = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.equipped = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.stashed = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.bound = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.base = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.rank = parse_u32_bounded(&data, &mut at, b'\t', 5);
        row.current = parse_u32_bounded(&data, &mut at, b'\t', 6);
        row.maximum = parse_u32_bounded(&data, &mut at, b'\t', 7);
        row.stock = parse_u32_bounded(&data, &mut at, b'\t', 8);
        row.quantity = parse_u32_bounded(&data, &mut at, b'\t', 9);
        row.whole = parse_u32_bounded(&data, &mut at, b'\t', 10);

        let gold = parse_u64(&data, &mut at, b'\n');
        assert!(gold <= MAX_GOLD, "Field 11 out of bounds: {gold}");
        row.gold = gold;
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn quote(base: u32, rank: u32, current: u32, maximum: u32) -> u32 {
    if base == 0 {
        return 0;
    }
    let scaled = base << rank;
    if current * 2 < maximum {
        let ratio = f64::from(current) / f64::from(maximum);
        let truncated = (f64::from(scaled) * ratio) as u32;
        truncated.max(1)
    } else {
        scaled
    }
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let effective = if inp.whole != 0 {
            inp.stock
        } else {
            inp.quantity
        };

        let status = if inp.owned == 0 {
            1
        } else if inp.equipped != 0 {
            2
        } else if inp.stashed != 0 {
            3
        } else if inp.bound != 0 {
            4
        } else if inp.base == 0 {
            5
        } else if effective == 0 || effective > inp.stock {
            6
        } else {
            0
        };

        let (sold, remaining, earned, gold_after, action) = if status == 0 {
            let unit_price = quote(inp.base, inp.rank, inp.current, inp.maximum);
            let sold = effective;
            let remaining = inp.stock - effective;
            let earned = u64::from(sold) * u64::from(unit_price);
            let gold_after = inp.gold + earned;
            let action = if remaining > 0 { 1 } else { 2 };
            (sold, remaining, earned, gold_after, action)
        } else {
            (0, inp.stock, 0, inp.gold, 0)
        };

        let fits = if gold_after <= INT_MAX { 1 } else { 0 };

        *out = OutputRow {
            status,
            sold,
            remaining,
            earned,
            gold_after,
            action,
            fits,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += u64::from(row.status)
            + u64::from(row.sold)
            + u64::from(row.remaining)
            + row.earned
            + row.gold_after
            + u64::from(row.action)
            + u64::from(row.fits);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("sale.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.status,
                row.sold,
                row.remaining,
                row.earned,
                row.gold_after,
                row.action,
                row.fits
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
    let mut outputs = vec![OutputRow { status: 1, ..OutputRow::default() }; ROWS];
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
