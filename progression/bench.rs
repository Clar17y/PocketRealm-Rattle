//! Safe Rust benchmark worker for the bounded XP progression grant.
use std::env;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 200_000;
const MAX_INPUT_U64: u64 = 31_536_000_999;
const WINDOW_MS: u64 = 43_200_000;

const U32_BOUNDS: [(u32, u32); 11] = [
    (0, 3),             // category
    (0, 1_000_000_000), // skill_xp
    (1, 100),           // skill_level
    (0, 1_000_000_000), // window
    (0, 1_000_000_000), // raw
    (0, 100),           // guild
    (0, 100),           // shop
    (0, 1_000_000_000), // character_xp
    (1, 100),           // character_level
    (0, 1_000_000_000), // points
    (0, 23),            // hour
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    category: u32,
    skill_xp: u32,
    skill_level: u32,
    window: u32,
    raw: u32,
    guild: u32,
    shop: u32,
    character_xp: u32,
    character_level: u32,
    points: u32,
    last: u64,
    now: u64,
    hour: u32,
}

#[derive(Clone, Copy)]
struct OutputRow {
    cap: u32,
    index: u32,
    reset: u32,
    efficiency: f64,
    base_gain: u32,
    base_level: u32,
    window_after: u64,
    at_cap: u32,
    boosted: u32,
    skill_after: u64,
    level: u32,
    skill_points: u32,
    character_gain: u32,
    character_after: u64,
    character_level: u32,
    points_after: u64,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            cap: u32::MAX,
            index: u32::MAX,
            reset: u32::MAX,
            efficiency: f64::from_bits(u64::MAX),
            base_gain: u32::MAX,
            base_level: u32::MAX,
            window_after: u64::MAX,
            at_cap: u32::MAX,
            boosted: u32::MAX,
            skill_after: u64::MAX,
            level: u32::MAX,
            skill_points: u32::MAX,
            character_gain: u32::MAX,
            character_after: u64::MAX,
            character_level: u32::MAX,
            points_after: u64::MAX,
        }
    }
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, bound_idx: usize) -> u32 {
    let raw = parse_u64(data, at, delimiter);
    let (min, max) = U32_BOUNDS[bound_idx];
    assert!(
        raw >= u64::from(min) && raw <= u64::from(max),
        "Field out of bounds: {raw}"
    );
    raw as u32
}

fn parse_ts_bounded(data: &[u8], at: &mut usize, delimiter: u8) -> u64 {
    let raw = parse_u64(data, at, delimiter);
    assert!(raw <= MAX_INPUT_U64, "Timestamp out of bounds: {raw}");
    raw
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("grant.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.category = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.skill_xp = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.skill_level = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.window = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.raw = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.guild = parse_u32_bounded(&data, &mut at, b'\t', 5);
        row.shop = parse_u32_bounded(&data, &mut at, b'\t', 6);
        row.character_xp = parse_u32_bounded(&data, &mut at, b'\t', 7);
        row.character_level = parse_u32_bounded(&data, &mut at, b'\t', 8);
        row.points = parse_u32_bounded(&data, &mut at, b'\t', 9);
        row.last = parse_ts_bounded(&data, &mut at, b'\t');
        row.now = parse_ts_bounded(&data, &mut at, b'\t');
        row.hour = parse_u32_bounded(&data, &mut at, b'\n', 10);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn threshold(level: u32) -> u32 {
    if level < 2 {
        0
    } else {
        let scaled = 10 * level;
        let factor = if 100 < scaled { 100 } else { scaled };
        factor * level * level
    }
}

#[inline]
fn level_linear(total: u64) -> u32 {
    let mut level: u32 = 1;
    while level < 100 {
        let next = u64::from(threshold(level + 1));
        if total < next {
            break;
        }
        level += 1;
    }
    level
}

#[inline]
fn level_binary(total: u64) -> u32 {
    let mut lo: u32 = 1;
    let mut hi: u32 = 101;
    while lo + 1 < hi {
        let mid = lo + (hi - lo) / 2;
        if total < u64::from(threshold(mid)) {
            hi = mid;
        } else {
            lo = mid;
        }
    }
    lo
}

fn run<F: Fn(u64) -> u32>(inputs: &[InputRow], outputs: &mut [OutputRow], level_fn: F) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let cap: u32 = if inp.category < 1 { 7000 } else { 10000 };
        let index: u32 = inp.hour / 12;
        let reset: u32 = if inp.now >= inp.last && inp.now - inp.last >= WINDOW_MS {
            1
        } else {
            0
        };
        let active: u32 = if reset > 0 { 0 } else { inp.window };

        let efficiency: f64 = if active < cap {
            let r = f64::from(active) / f64::from(cap);
            (1.0_f64 - r * r).max(0.0_f64)
        } else {
            0.0_f64
        };

        let base_gain: u32 = (f64::from(inp.raw) * efficiency).round() as u32;
        let base_total: u64 = u64::from(inp.skill_xp) + u64::from(base_gain);
        let base_level: u32 = level_fn(base_total);
        let window_after: u64 = u64::from(active) + u64::from(base_gain);
        let at_cap: u32 = if window_after >= u64::from(cap) { 1 } else { 0 };

        let boosted: u32 = if inp.guild + inp.shop > 0 {
            let guild_r = f64::from(inp.guild) / 100.0_f64;
            let shop_r = f64::from(inp.shop) / 100.0_f64;
            let bonus = (guild_r + shop_r).min(0.5_f64);
            (f64::from(base_gain) * (1.0_f64 + bonus)).floor() as u32
        } else {
            base_gain
        };

        let skill_after: u64 = u64::from(inp.skill_xp) + u64::from(boosted);
        let level: u32 = level_fn(skill_after);
        let skill_points: u32 = level.saturating_sub(inp.skill_level);
        let character_gain: u32 = (f64::from(boosted) * 0.3_f64).floor() as u32;
        let character_after: u64 = u64::from(inp.character_xp) + u64::from(character_gain);
        let character_level: u32 = level_fn(character_after);
        let attribute_gain: u32 = character_level.saturating_sub(inp.character_level);
        let points_after: u64 = u64::from(inp.points) + u64::from(attribute_gain);

        *out = OutputRow {
            cap,
            index,
            reset,
            efficiency,
            base_gain,
            base_level,
            window_after,
            at_cap,
            boosted,
            skill_after,
            level,
            skill_points,
            character_gain,
            character_after,
            character_level,
            points_after,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let bits = row.efficiency.to_bits();
        let eff_chk = ((bits >> 32) as u32) ^ (bits as u32);
        sum += u64::from(row.cap)
            + u64::from(row.index)
            + u64::from(row.reset)
            + u64::from(eff_chk)
            + u64::from(row.base_gain)
            + u64::from(row.base_level)
            + row.window_after
            + u64::from(row.at_cap)
            + u64::from(row.boosted)
            + row.skill_after
            + u64::from(row.level)
            + u64::from(row.skill_points)
            + u64::from(row.character_gain)
            + row.character_after
            + u64::from(row.character_level)
            + row.points_after;
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("grant.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.cap,
                row.index,
                row.reset,
                row.efficiency.to_bits(),
                row.base_gain,
                row.base_level,
                row.window_after,
                row.at_cap,
                row.boosted,
                row.skill_after,
                row.level,
                row.skill_points,
                row.character_gain,
                row.character_after,
                row.character_level,
                row.points_after
            )?;
        }
        out.flush()?;
    }
    Ok(())
}

fn main() -> io::Result<()> {
    let args: Vec<String> = env::args().collect();
    if args.len() != 2 || (args[1] != "linear" && args[1] != "binary") {
        panic!("Usage: bench <linear|binary>");
    }
    let use_binary = args[1] == "binary";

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
                if use_binary {
                    run(&inputs, &mut outputs, level_binary);
                } else {
                    run(&inputs, &mut outputs, level_linear);
                }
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
