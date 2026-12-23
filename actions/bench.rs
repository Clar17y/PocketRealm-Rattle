//! Safe Rust benchmark worker for conditional action slots, guarded affordability, and pin fallback.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 160_000;
const MAX_STAT: u32 = 1_000_000;

const U32_BOUNDS: [(u32, u32); 14] = [
    (1, u32::MAX), // round
    (1, 64),       // count
    (0, 1),        // conditional
    (0, 1),        // met
    (0, 1),        // pin
    (0, 1),        // present
    (0, MAX_STAT), // s
    (0, MAX_STAT), // m
    (0, 2),        // ak
    (0, MAX_STAT), // asc
    (0, MAX_STAT), // amc
    (0, 2),        // bk
    (0, MAX_STAT), // bsc
    (0, MAX_STAT), // bmc
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    round: u32,
    count: u32,
    conditional: u32,
    met: u32,
    pin: u32,
    present: u32,
    s: u32,
    m: u32,
    ak: u32,
    asc: u32,
    amc: u32,
    bk: u32,
    bsc: u32,
    bmc: u32,
}

#[derive(Clone, Copy, Default)]
struct OutputRow {
    selected: u32,
    intended: u32,
    actual: u32,
    forced: u32,
    exhausted: u32,
    reason: u32,
    alternate: u32,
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
    let data = fs::read("choose.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        row.round = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.count = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.conditional = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.met = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.pin = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.present = parse_u32_bounded(&data, &mut at, b'\t', 5);
        row.s = parse_u32_bounded(&data, &mut at, b'\t', 6);
        row.m = parse_u32_bounded(&data, &mut at, b'\t', 7);
        row.ak = parse_u32_bounded(&data, &mut at, b'\t', 8);
        row.asc = parse_u32_bounded(&data, &mut at, b'\t', 9);
        row.amc = parse_u32_bounded(&data, &mut at, b'\t', 10);
        row.bk = parse_u32_bounded(&data, &mut at, b'\t', 11);
        row.bsc = parse_u32_bounded(&data, &mut at, b'\t', 12);
        row.bmc = parse_u32_bounded(&data, &mut at, b'\n', 13);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let selected = (inp.round - 1) % inp.count;
        let intended = u32::from(inp.present != 0 && inp.conditional != 0 && inp.met != 0);

        let mut actual = 2u32;
        let mut forced = 0u32;
        let mut exhausted = 0u32;
        let mut reason = 0u32;
        let mut alternate = 0u32;

        if inp.pin != 0 {
            forced = 1;
        } else {
            let (ik, isc, imc) = if intended == 0 {
                (inp.ak, inp.asc, inp.amc)
            } else {
                (inp.bk, inp.bsc, inp.bmc)
            };

            if ik == 0 {
                exhausted = 1;
                reason = 4;
            } else {
                let stamina_ok = ik == 2 || inp.s >= isc;
                let mana_ok = inp.m >= imc;
                if stamina_ok && mana_ok {
                    actual = intended;
                    if inp.conditional != 0 && inp.present != 0 {
                        let (ok, osc, omc) = if intended == 0 {
                            (inp.bk, inp.bsc, inp.bmc)
                        } else {
                            (inp.ak, inp.asc, inp.amc)
                        };
                        if ok != 0 && (ok == 2 || inp.s >= osc) && inp.m >= omc {
                            alternate = if intended == 0 { 2 } else { 1 };
                        }
                    }
                } else {
                    exhausted = 1;
                    reason = u32::from(inp.s < isc) | (u32::from(inp.m < imc) << 1);
                }
            }
        }

        *out = OutputRow {
            selected,
            intended,
            actual,
            forced,
            exhausted,
            reason,
            alternate,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += u64::from(row.selected)
            + u64::from(row.intended)
            + u64::from(row.actual)
            + u64::from(row.forced)
            + u64::from(row.exhausted)
            + u64::from(row.reason)
            + u64::from(row.alternate);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("choose.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.selected,
                row.intended,
                row.actual,
                row.forced,
                row.exhausted,
                row.reason,
                row.alternate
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
            selected: 1,
            ..OutputRow::default()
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
