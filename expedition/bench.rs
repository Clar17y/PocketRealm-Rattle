//! Safe Rust benchmark worker for expedition room & mob generation.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 24_000;
const MAX_DRAWS: usize = 36;
const OUT_STRIDE: usize = 58;
const DRAWS_BY_TIER: [usize; 3] = [18, 26, 36];
const NON_BOSS_LEN: [usize; 3] = [4, 5, 7];
const ROW_OUT_LEN: [usize; 3] = [33, 44, 58];
const MAX_DRAW_BITS: u64 = 0x3ff0_0000_0000_0000; // binary64 1.0 (exclusive upper bound)

const COMP_0: [u8; 4] = [0, 0, 0, 1];
const COMP_1: [u8; 5] = [0, 0, 0, 1, 2];
const COMP_2: [u8; 7] = [0, 0, 0, 1, 1, 2, 3];

#[derive(Clone, Copy)]
struct InputRow {
    tier: u8,
    draws: [f64; MAX_DRAWS],
}

impl Default for InputRow {
    fn default() -> Self {
        Self {
            tier: 0,
            draws: [0.0; MAX_DRAWS],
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

fn parse_draw(data: &[u8], at: &mut usize, delimiter: u8) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    assert!(bits < MAX_DRAW_BITS, "Draw bits out of [0, 1) range: {bits}");
    f64::from_bits(bits)
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("layout.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let tier = parse_u64(&data, &mut at, b'\t');
        assert!(tier <= 2, "Tier out of bounds: {tier}");
        row.tier = tier as u8;

        let theme = parse_u64(&data, &mut at, b'\t');
        assert!(theme <= 3, "Theme out of bounds: {theme}");

        let draw_count = DRAWS_BY_TIER[tier as usize];
        for d in 0..draw_count {
            let delim = if d + 1 == draw_count { b'\n' } else { b'\t' };
            row.draws[d] = parse_draw(&data, &mut at, delim);
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [u32], scratch: &mut [u8; 8]) {
    for (i, inp) in inputs.iter().enumerate() {
        let tier = inp.tier as usize;
        let non_boss_len = NON_BOSS_LEN[tier];
        match tier {
            0 => scratch[..4].copy_from_slice(&COMP_0),
            1 => scratch[..5].copy_from_slice(&COMP_1),
            _ => scratch[..7].copy_from_slice(&COMP_2),
        }

        let mut d_at = 0usize;
        for k in (1..non_boss_len).rev() {
            let j = (inp.draws[d_at] * ((k + 1) as f64)).floor() as usize;
            d_at += 1;
            scratch.swap(k, j);
        }
        scratch[non_boss_len] = 4;

        let room_count = non_boss_len + 1;
        let base = i * OUT_STRIDE;
        let mut o = base;
        outputs[o] = room_count as u32;
        o += 1;
        let used_idx = o;
        o += 1;

        let high = u32::from(tier > 0);
        for r in 0..room_count {
            let kind = scratch[r];
            match kind {
                0 => {
                    let count = 4 + high;
                    outputs[o] = 0;
                    outputs[o + 1] = count;
                    outputs[o + 2] = 0;
                    o += 3;
                    for _ in 0..count {
                        outputs[o] = (inp.draws[d_at] * 2.0).floor() as u32;
                        d_at += 1;
                        o += 1;
                    }
                }
                1 => {
                    let count = 3 + high;
                    outputs[o] = 1;
                    outputs[o + 1] = count;
                    outputs[o + 2] = 0;
                    o += 3;
                    for _ in 0..count {
                        outputs[o] = 2 + (inp.draws[d_at] * 2.0).floor() as u32;
                        d_at += 1;
                        o += 1;
                    }
                }
                2 => {
                    let add_count = 2 + high;
                    outputs[o] = 2;
                    outputs[o + 1] = 1 + add_count;
                    outputs[o + 2] = 0;
                    outputs[o + 3] = 4;
                    o += 4;
                    for _ in 0..add_count {
                        outputs[o] = 5 + (inp.draws[d_at] * 2.0).floor() as u32;
                        d_at += 1;
                        o += 1;
                    }
                }
                3 => {
                    let count = 3 + high;
                    outputs[o] = 3;
                    outputs[o + 1] = count;
                    outputs[o + 2] = 1;
                    o += 3;
                    for _ in 0..count {
                        outputs[o] = (inp.draws[d_at] * 2.0).floor() as u32;
                        d_at += 1;
                        o += 1;
                    }
                }
                _ => {
                    outputs[o] = 4;
                    outputs[o + 1] = 1;
                    outputs[o + 2] = 0;
                    outputs[o + 3] = 7;
                    o += 4;
                }
            }
        }
        outputs[used_idx] = d_at as u32;
    }
}

fn checksum(inputs: &[InputRow], outputs: &[u32]) -> u64 {
    let mut sum = 0u64;
    for (i, inp) in inputs.iter().enumerate() {
        let len = ROW_OUT_LEN[inp.tier as usize];
        let base = i * OUT_STRIDE;
        for &v in &outputs[base..base + len] {
            sum += u64::from(v);
        }
    }
    sum
}

fn dump(inputs: &[InputRow], outputs: &[u32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("layout.rust.tsv")?);
        for (i, inp) in inputs.iter().enumerate() {
            let len = ROW_OUT_LEN[inp.tier as usize];
            let base = i * OUT_STRIDE;
            write!(out, "{}", i + 1)?;
            for &v in &outputs[base..base + len] {
                write!(out, "\t{v}")?;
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
    let mut outputs = vec![u32::MAX; ROWS * OUT_STRIDE];
    let mut scratch = [0xffu8; 8];
    println!("READY {}", parse_ns);
    io::stdout().flush()?;

    for command in io::stdin().lines() {
        let command = command?;
        match command.as_str() {
            "RUN" => {
                let begin = Instant::now();
                run(&inputs, &mut outputs, &mut scratch);
                let elapsed_ns = begin.elapsed().as_nanos();
                println!("RESULT {} {}", elapsed_ns, checksum(&inputs, &outputs));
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
