//! Safe Rust benchmark worker for ordered group healing and threat.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 30_000;
const MAX_N: usize = 4096;
const OUT_STRIDE: usize = 6;

#[derive(Clone, Copy)]
struct Participant {
    hp: u32,
    cap: u32,
    supportive: u8,
    kind: u8,
    manual: u32,
    flat: u32,
    fraction: f64,
    matched: u8,
    prior: u32,
}

struct Prepared {
    group_counts: Vec<u32>,
    participants: Vec<Participant>,
    total_outputs: usize,
    max_n: usize,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: u32, max: u32, label: &str) -> u32 {
    let val = parse_u32(data, at, delimiter);
    assert!(val >= min && val <= max, "{label} out of bounds: {val}");
    val
}

fn parse_u64(data: &[u8], at: &mut usize, delimiter: u8) -> u64 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("u64 overflow in TSV");
        *at += 1;
    }
    assert!(
        *at > start && *at < data.len() && data[*at] == delimiter,
        "Malformed TSV"
    );
    *at += 1;
    n
}

fn parse_n(data: &[u8], at: &mut usize) -> u32 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("Integer overflow in TSV");
        assert!(n <= MAX_N as u64, "n out of bounds: {n}");
        *at += 1;
    }
    assert!(*at > start && *at < data.len(), "Malformed TSV");
    let expected_delim = if n == 0 { b'\n' } else { b'\t' };
    assert!(data[*at] == expected_delim, "Malformed TSV");
    *at += 1;
    n as u32
}

fn load() -> io::Result<Prepared> {
    let data = fs::read("group.in")?;
    let mut group_counts = Vec::with_capacity(ROWS);
    let mut participants = Vec::with_capacity(262_144);
    let mut total_outputs: usize = 0;
    let mut max_n: usize = 0;
    let mut at = 0usize;

    for g in 0..ROWS {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (g + 1) as u32, "Invalid row ID");

        let n = parse_n(&data, &mut at);
        let n_usize = n as usize;
        group_counts.push(n);
        total_outputs += 1 + n_usize * OUT_STRIDE;
        if n_usize > max_n {
            max_n = n_usize;
        }

        for i in 0..n_usize {
            let last_delim = if i + 1 == n_usize { b'\n' } else { b'\t' };
            let hp = parse_u32_bounded(&data, &mut at, b'\t', 0, 1_000_000, "hp");
            let cap = parse_u32_bounded(&data, &mut at, b'\t', 1, 1_000_000, "cap");
            let supportive = parse_u32_bounded(&data, &mut at, b'\t', 0, 1, "supportive") as u8;
            let kind = parse_u32_bounded(&data, &mut at, b'\t', 0, 3, "kind") as u8;
            let manual = parse_u32_bounded(&data, &mut at, b'\t', 0, n + 1, "manual");
            let flat = parse_u32_bounded(&data, &mut at, b'\t', 0, 1_000_000, "flat");
            let frac_bits = parse_u64(&data, &mut at, b'\t');
            let fraction = f64::from_bits(frac_bits);
            assert!(
                fraction.is_finite() && (0.0..=10.0).contains(&fraction),
                "Fraction out of bounds: {fraction}"
            );
            let matched = parse_u32_bounded(&data, &mut at, b'\t', 0, 1, "matched") as u8;
            let prior = parse_u32_bounded(&data, &mut at, last_delim, 0, 1_000_000_000, "prior");

            participants.push(Participant {
                hp,
                cap,
                supportive,
                kind,
                manual,
                flat,
                fraction,
                matched,
                prior,
            });
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(Prepared {
        group_counts,
        participants,
        total_outputs,
        max_n,
    })
}

fn run(
    prepared: &Prepared,
    outputs: &mut [u32],
    cur_hp: &mut [i32],
    healing_done: &mut [i32],
    recorded_target: &mut [u32],
) {
    let mut p = 0usize;
    let mut out_offset = 0usize;

    for &n_u32 in &prepared.group_counts {
        let n = n_u32 as usize;
        let group = &prepared.participants[p..p + n];

        for i in 0..n {
            cur_hp[i] = group[i].hp as i32;
            healing_done[i] = 0;
            recorded_target[i] = 0;
        }

        for i in 0..n {
            if cur_hp[i] == 0 || group[i].supportive == 0 {
                continue;
            }
            let k = group[i].kind;
            if k != 1 && k != 2 {
                continue;
            }

            let amount = (group[i].flat as i32)
                + (group[i].fraction * f64::from(group[i].cap)).floor() as i32;

            let mut target = i;
            if k == 2 {
                let m = group[i].manual as usize;
                if m >= 1 && m <= n && cur_hp[m - 1] > 0 {
                    target = m - 1;
                } else {
                    let mut best_hp = i32::MAX;
                    let mut best_idx = None;
                    for j in 0..n {
                        if j == i {
                            continue;
                        }
                        let h = cur_hp[j];
                        if h > 0 && h < best_hp {
                            best_hp = h;
                            best_idx = Some(j);
                        }
                    }
                    if let Some(idx) = best_idx {
                        target = idx;
                    }
                }
                recorded_target[i] = (target + 1) as u32;
            }

            let before = cur_hp[target];
            let after = (before + amount).min(group[target].cap as i32);
            cur_hp[target] = after;
            healing_done[i] += after - before;
        }

        outputs[out_offset] = n_u32;
        out_offset += 1;
        for i in 0..n {
            let done = healing_done[i];
            let half = i64::from(group[i].prior)
                + if group[i].matched != 0 {
                    i64::from(done)
                } else {
                    0
                };
            outputs[out_offset] = cur_hp[i] as u32;
            outputs[out_offset + 1] = recorded_target[i];
            outputs[out_offset + 2] = done.max(0) as u32;
            outputs[out_offset + 3] = (-done).max(0) as u32;
            outputs[out_offset + 4] = half.max(0) as u32;
            outputs[out_offset + 5] = (-half).max(0) as u32;
            out_offset += OUT_STRIDE;
        }

        p += n;
    }
}

fn checksum(outputs: &[u32]) -> u64 {
    let mut sum = 0u64;
    for &val in outputs {
        sum += u64::from(val);
    }
    sum
}

fn dump(outputs: &[u32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("group.rust.tsv")?);
        let mut offset = 0usize;
        for g in 0..ROWS {
            let n = outputs[offset] as usize;
            offset += 1;
            write!(out, "{}\t{}", g + 1, n)?;
            let end = offset + n * OUT_STRIDE;
            while offset < end {
                write!(out, "\t{}", outputs[offset])?;
                offset += 1;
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
    let prepared = load()?;
    let parse_ns = start.elapsed().as_nanos();

    let mut outputs = vec![1u32; prepared.total_outputs];
    let mut cur_hp = vec![1i32; prepared.max_n];
    let mut healing_done = vec![1i32; prepared.max_n];
    let mut recorded_target = vec![1u32; prepared.max_n];

    println!("READY {}", parse_ns);
    io::stdout().flush()?;

    for command in io::stdin().lines() {
        let command = command?;
        match command.as_str() {
            "RUN" => {
                let begin = Instant::now();
                run(
                    &prepared,
                    &mut outputs,
                    &mut cur_hp,
                    &mut healing_done,
                    &mut recorded_target,
                );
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
