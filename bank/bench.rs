//! Safe Rust benchmark worker for the bounded conditional turn write slice.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 313_584;
const IN_STRIDE: usize = 18;
const OUT_STRIDE: usize = 8;
const MAX_MS: u64 = 31_536_000_999;

const BOUNDS: [(u64, u64); IN_STRIDE] = [
    (0, 1),      // tier
    (0, 1),      // refund
    (0, 95_042), // amount
    (0, 1),      // s0.present
    (0, 95_041), // s0.stored
    (0, 99),     // s0.carry
    (0, MAX_MS), // s0.elapsed
    (0, 1),      // s0.matched
    (0, 1),      // s1.present
    (0, 95_041), // s1.stored
    (0, 99),     // s1.carry
    (0, MAX_MS), // s1.elapsed
    (0, 1),      // s1.matched
    (0, 1),      // s2.present
    (0, 95_041), // s2.stored
    (0, 99),     // s2.carry
    (0, MAX_MS), // s2.elapsed
    (0, 1),      // s2.matched
];

fn parse_u64(data: &[u8], at: &mut usize, delimiter: u8) -> u64 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n * 10 + u64::from(data[*at] - b'0');
        assert!(n <= MAX_MS, "Integer overflow in TSV");
        *at += 1;
    }
    assert!(*at > start && *at < data.len() && data[*at] == delimiter, "Malformed TSV");
    *at += 1;
    n
}

fn load() -> io::Result<Vec<u64>> {
    let data = fs::read("calls.in")?;
    let mut inputs = vec![0u64; ROWS * IN_STRIDE];
    let mut at = 0usize;

    for i in 0..ROWS {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id as usize == i + 1, "Invalid row ID");
        let base = i * IN_STRIDE;
        for f in 0..IN_STRIDE {
            let delimiter = if f + 1 == IN_STRIDE { b'\n' } else { b'\t' };
            let value = parse_u64(&data, &mut at, delimiter);
            let (min, max) = BOUNDS[f];
            assert!(value >= min && value <= max, "Field {f} out of bounds: {value}");
            inputs[base + f] = value;
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn write_fail(out: &mut [i32], code: i32, reads: i32, updates: i32) {
    out[0] = code;
    out[1] = reads;
    out[2] = updates;
    out[3] = 0;
    out[4] = 0;
    out[5] = 0;
    out[6] = 0;
    out[7] = -1;
}

fn run(inputs: &[u64], outputs: &mut [i32]) {
    for (inp, out) in inputs
        .chunks_exact(IN_STRIDE)
        .zip(outputs.chunks_exact_mut(OUT_STRIDE))
    {
        let tier = inp[0];
        let refund = inp[1];
        let amount = inp[2];

        if amount < 1 {
            write_fail(out, 1, 0, 0);
            continue;
        }

        let cap = if tier != 0 { 95_040u64 } else { 64_800u64 };
        let speed = if tier != 0 { 110u64 } else { 100u64 };
        let mut updates = 0i32;
        let mut done = false;

        for s in 0..3usize {
            let sb = 3 + s * 5;
            if inp[sb] == 0 {
                write_fail(out, 2, (s + 1) as i32, updates);
                done = true;
                break;
            }

            let stored = inp[sb + 1];
            let carry = inp[sb + 2];
            let elapsed = inp[sb + 3];
            let matched = inp[sb + 4];

            let total = 100 * stored + carry + (elapsed / 1000) * speed;
            let previous = (total / 100).min(cap);

            if refund == 0 && previous < amount {
                write_fail(out, 3, (s + 1) as i32, updates);
                done = true;
                break;
            }

            let after = if refund != 0 {
                (previous + amount).min(cap)
            } else {
                previous - amount
            };
            let saved = if after == cap { 0 } else { total % 100 };
            updates += 1;

            if matched != 0 {
                let gap = (cap - after) * 100 - saved;
                let ticks = if gap > 0 { 1 + (gap - 1) / speed } else { 0 };
                out[0] = 0;
                out[1] = (s + 1) as i32;
                out[2] = updates;
                out[3] = previous as i32;
                out[4] = after as i32;
                out[5] = saved as i32;
                out[6] = amount as i32;
                out[7] = if ticks > 0 { (ticks * 1000) as i32 } else { -1 };
                done = true;
                break;
            }
        }

        if !done {
            write_fail(out, 4, 3, updates);
        }
    }
}

fn checksum(outputs: &[i32]) -> u64 {
    let mut sum = 0u64;
    for &value in outputs {
        sum += (i64::from(value) + 1) as u64;
    }
    sum
}

fn dump(outputs: &[i32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("calls.rust.tsv")?);
        for (i, row) in outputs.chunks_exact(OUT_STRIDE).enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7]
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
    let mut outputs = vec![-1i32; ROWS * OUT_STRIDE];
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
