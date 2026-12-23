//! Safe Rust benchmark worker for whole linked exploration tapes.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 4096;
const MAX_TURNS: usize = 2500;

#[derive(Clone, Copy, Default)]
struct TourRow {
    turns: u32,
    cache_present: u8,
    spawn: f64,
    site_factor: f64,
    resource_factor: f64,
    cache_value: f64,
    base_exit: f64,
    percent: f64,
    draw_offset: usize,
    out_offset: usize,
}

struct Inputs {
    rows: Vec<TourRow>,
    draws: Vec<f64>,
    total_outputs: usize,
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
    let data = fs::read("tours.in")?;
    let mut rows = vec![TourRow::default(); ROWS];
    let mut draws = Vec::with_capacity(1 << 20);
    let mut total_outputs = 0usize;
    let mut at = 0usize;

    for (i, row) in rows.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let n = parse_u32_bounded(&data, &mut at, b'\t', MAX_TURNS as u64);
        row.turns = n;
        row.spawn = parse_f64_bounded(&data, &mut at, b'\t', 0.0, 1000.0, false);
        row.site_factor = parse_f64_bounded(&data, &mut at, b'\t', 0.0, 1000.0, false);
        row.resource_factor = parse_f64_bounded(&data, &mut at, b'\t', 0.0, 1000.0, false);
        row.cache_present = parse_u32_bounded(&data, &mut at, b'\t', 1) as u8;
        row.cache_value = parse_f64_bounded(&data, &mut at, b'\t', -1.0, 20.0, false);
        row.base_exit = parse_f64_bounded(&data, &mut at, b'\t', -1.0, 20.0, false);
        row.percent = parse_f64_bounded(
            &data,
            &mut at,
            if n == 0 { b'\n' } else { b'\t' },
            -100.0,
            200.0,
            false,
        );

        let draw_count = 6 * (n as usize);
        row.draw_offset = draws.len();
        for d in 0..draw_count {
            let delim = if d + 1 == draw_count { b'\n' } else { b'\t' };
            draws.push(parse_f64_bounded(&data, &mut at, delim, 0.0, 1.0, true));
        }

        row.out_offset = total_outputs;
        total_outputs += 3 + (n as usize);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(Inputs {
        rows,
        draws,
        total_outputs,
    })
}

fn run(inputs: &Inputs, outputs: &mut [u32]) {
    let draws = &inputs.draws;
    for row in &inputs.rows {
        let n = row.turns as usize;
        let cache_chance = if row.cache_present != 0 {
            row.cache_value
        } else {
            0.0002
        };

        let exit_chance = if row.base_exit <= 0.0 {
            0.0
        } else if row.percent <= 50.0 {
            row.base_exit
        } else {
            let raw_progress = (row.percent - 50.0) / 50.0;
            let progress = if raw_progress < 1.0 {
                raw_progress
            } else {
                1.0
            };
            row.base_exit * (1.0 + 19.0 * progress * progress)
        };

        let ambush_chance = 0.005 * row.spawn;
        let site_chance = 0.0015 * row.spawn * row.site_factor;
        let resource_chance = 0.0005 * row.resource_factor;

        let mut cursor = row.draw_offset;
        let mut exit_active = exit_chance > 0.0;
        let mut event_active = true;
        let o = row.out_offset;
        let mut mask_at = o + 3;

        for _ in 0..n {
            let mut mask = 0u32;
            if draws[cursor] < ambush_chance {
                mask |= 1;
            }
            cursor += 1;
            if draws[cursor] < site_chance {
                mask |= 2;
            }
            cursor += 1;
            if draws[cursor] < resource_chance {
                mask |= 4;
            }
            cursor += 1;
            if draws[cursor] < cache_chance {
                mask |= 8;
            }
            cursor += 1;
            if exit_active {
                if draws[cursor] < exit_chance {
                    mask |= 16;
                    exit_active = false;
                }
                cursor += 1;
            }
            if event_active {
                if draws[cursor] < 0.0001 {
                    mask |= 32;
                    event_active = false;
                }
                cursor += 1;
            }
            outputs[mask_at] = mask;
            mask_at += 1;
        }

        outputs[o] = (cursor - row.draw_offset) as u32;
        outputs[o + 1] = u32::from(exit_active);
        outputs[o + 2] = u32::from(event_active);
    }
}

fn checksum(outputs: &[u32]) -> u64 {
    outputs.iter().map(|&v| u64::from(v)).sum()
}

fn dump(inputs: &Inputs, outputs: &[u32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("tours.rust.tsv")?);
        for (i, row) in inputs.rows.iter().enumerate() {
            let o = row.out_offset;
            let n = row.turns as usize;
            write!(
                out,
                "{}\t{}\t{}\t{}",
                i + 1,
                outputs[o],
                outputs[o + 1],
                outputs[o + 2]
            )?;
            for &mask in &outputs[o + 3..o + 3 + n] {
                write!(out, "\t{}", mask)?;
            }
            writeln!(out)?;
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
    let mut outputs = vec![u32::MAX; inputs.total_outputs];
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
                dump(&inputs, &outputs)?;
                println!("DUMPED");
            }
            "QUIT" => break,
            _ => panic!("Unknown benchmark command"),
        }
        io::stdout().flush()?;
    }

    Ok(())
}
