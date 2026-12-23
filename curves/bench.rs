//! Safe Rust benchmark worker for exploration probability estimation.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 100_000;
const NEG_ZERO_BITS: u64 = 0x8000_0000_0000_0000;

#[derive(Clone, Copy, Default)]
struct InputRow {
    n: u32,
    exit: f64,
    numeric: u32,
    sp: u32,
    spawn: f64,
    sip: u32,
    site: f64,
    rp: u32,
    resource: f64,
    cp: u32,
    cache: f64,
    lp: u32,
    legacy: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    n: u32,
    ambush_chance: f64,
    site_chance: f64,
    resource_chance: f64,
    cache_chance: f64,
    exit_chance: f64,
    expected_ambushes: f64,
    expected_sites: f64,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            n: u32::MAX,
            ambush_chance: -1.0,
            site_chance: -1.0,
            resource_chance: -1.0,
            cache_chance: -1.0,
            exit_chance: -1.0,
            expected_ambushes: -1.0,
            expected_sites: -1.0,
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
    let val = parse_u64(data, at, delimiter);
    assert!(
        val >= u64::from(min) && val <= u64::from(max),
        "Integer field out of bounds: {val}"
    );
    val as u32
}

fn parse_f64_bits_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: f64, max: f64) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    let val = f64::from_bits(bits);
    assert!(
        val.is_finite() && bits != NEG_ZERO_BITS && val >= min && val <= max,
        "Float field out of bounds or invalid: {val} (bits={bits})"
    );
    val
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("estimate.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.n = parse_u32_bounded(&data, &mut at, b'\t', 0, 2500);
        row.exit = parse_f64_bits_bounded(&data, &mut at, b'\t', -1.0, 400.0);
        row.numeric = parse_u32_bounded(&data, &mut at, b'\t', 0, 1);
        row.sp = parse_u32_bounded(&data, &mut at, b'\t', 0, 1);
        row.spawn = parse_f64_bits_bounded(&data, &mut at, b'\t', 0.0, 1000.0);
        row.sip = parse_u32_bounded(&data, &mut at, b'\t', 0, 1);
        row.site = parse_f64_bits_bounded(&data, &mut at, b'\t', 0.0, 1000.0);
        row.rp = parse_u32_bounded(&data, &mut at, b'\t', 0, 1);
        row.resource = parse_f64_bits_bounded(&data, &mut at, b'\t', 0.0, 1000.0);
        row.cp = parse_u32_bounded(&data, &mut at, b'\t', 0, 1);
        row.cache = parse_f64_bits_bounded(&data, &mut at, b'\t', -1.0, 20.0);
        row.lp = parse_u32_bounded(&data, &mut at, b'\t', 0, 1);
        row.legacy = parse_f64_bits_bounded(&data, &mut at, b'\n', -1.0, 20.0);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn cumulative(p: f64, n: u32) -> f64 {
    if n == 0 || p <= 0.0 {
        return 0.0;
    }
    if p >= 1.0 {
        return 1.0;
    }
    let c = 1.0 - p;
    let pow = if n == 2 {
        c * c
    } else {
        c.powf(f64::from(n))
    };
    1.0 - pow
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let n = inp.n;
        let numeric = inp.numeric != 0;
        let spawn = if inp.sp != 0 { inp.spawn } else { 1.0 };
        let site = if !numeric && inp.sip != 0 {
            inp.site
        } else {
            1.0
        };
        let resource = if !numeric && inp.rp != 0 {
            inp.resource
        } else {
            1.0
        };
        let cache = if numeric {
            if inp.lp != 0 {
                inp.legacy
            } else {
                0.0002
            }
        } else if inp.cp != 0 {
            inp.cache
        } else {
            0.0002
        };

        let ambush_rate = 0.005 * spawn;
        let site_rate = 0.0015 * spawn * site;
        let resource_rate = 0.0005 * resource;
        let n_f = f64::from(n);

        *out = OutputRow {
            n,
            ambush_chance: cumulative(ambush_rate, n),
            site_chance: cumulative(site_rate, n),
            resource_chance: cumulative(resource_rate, n),
            cache_chance: cumulative(cache, n),
            exit_chance: cumulative(inp.exit, n),
            expected_ambushes: ambush_rate * n_f,
            expected_sites: site_rate * n_f,
        };
    }
}

#[inline]
fn fold_bits(val: f64) -> u64 {
    let bits = val.to_bits();
    (bits >> 32) ^ (bits & 0xffff_ffff)
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += u64::from(row.n)
            + fold_bits(row.ambush_chance)
            + fold_bits(row.site_chance)
            + fold_bits(row.resource_chance)
            + fold_bits(row.cache_chance)
            + fold_bits(row.exit_chance)
            + fold_bits(row.expected_ambushes)
            + fold_bits(row.expected_sites);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("estimate.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.n,
                row.ambush_chance.to_bits(),
                row.site_chance.to_bits(),
                row.resource_chance.to_bits(),
                row.cache_chance.to_bits(),
                row.exit_chance.to_bits(),
                row.expected_ambushes.to_bits(),
                row.expected_sites.to_bits()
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
