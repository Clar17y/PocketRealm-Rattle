//! Safe Rust benchmark worker for ordered encounter site role assignment.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 50_000;

#[derive(Clone, Copy, Default)]
struct InputRow {
    count: u32,
    a: u32,
    b: u32,
    c: u32,
    d: u32,
    mask: u32,
    draw: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    used: u32,
    elites: u32,
    bosses: u32,
    early: u32,
    final_cnt: u32,
    total: u32,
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

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("site.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        let count = parse_u32(&data, &mut at, b'\t');
        assert!(count <= 4, "Room count out of bounds: {count}");
        let a = parse_u32(&data, &mut at, b'\t');
        let b = parse_u32(&data, &mut at, b'\t');
        let c = parse_u32(&data, &mut at, b'\t');
        let d = parse_u32(&data, &mut at, b'\t');
        assert!(a <= 20 && b <= 20 && c <= 20 && d <= 20, "Room mob count out of bounds");
        assert!(
            (count >= 1 || a == 0)
                && (count >= 2 || b == 0)
                && (count >= 3 || c == 0)
                && (count >= 4 || d == 0),
            "Non-zero padding on row {}",
            i + 1
        );
        let n = a + b + c + d;
        assert!(n <= 20, "Total mob count out of bounds: {n}");
        let mask = parse_u32(&data, &mut at, b'\t');
        assert!(mask < (1u32 << n), "Invalid mask bits on row {}", i + 1);

        let draw_bits = parse_u64(&data, &mut at, b'\n');
        let draw = f64::from_bits(draw_bits);
        assert!(
            (draw_bits >> 63) == 0 && draw.is_finite() && (0.0..1.0).contains(&draw),
            "Invalid draw bits on row {}",
            i + 1
        );

        *row = InputRow {
            count,
            a,
            b,
            c,
            d,
            mask,
            draw,
        };
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let count = inp.count;
        let n = inp.a + inp.b + inp.c + inp.d;
        let final_size = match count {
            0 => 0,
            1 => inp.a,
            2 => inp.b,
            3 => inp.c,
            _ => inp.d,
        };
        let early_size = n - final_size;
        let early_full = (1u32 << early_size) - 1;

        let mut early_bits = inp.mask & early_full;
        let mut final_bits = inp.mask >> early_size;
        let mut used = n;
        let mut bosses = 0u32;
        let mut early_cnt = early_bits.count_ones();
        let mut final_cnt = final_bits.count_ones();

        if count >= 3 && n > 0 {
            used = n + 1;
            let has_boss = final_size >= 2 && inp.draw < 0.35;
            let mut final_avail = final_size;
            if has_boss {
                bosses = 1u32 << (n - 1);
                final_avail = final_size - 1;
                final_bits &= !(1u32 << final_avail);
                final_cnt = final_bits.count_ones();
            }

            if final_size > 0 {
                if final_cnt == 0 {
                    final_bits |= 1u32 << (final_avail - 1);
                    final_cnt = 1;
                    if !has_boss && early_cnt == 1 {
                        early_bits = 0;
                        early_cnt = 0;
                    }
                }
            } else {
                let early_trash = early_full & !early_bits;
                if early_trash != 0 {
                    early_bits |= 1u32 << (31 - early_trash.leading_zeros());
                    early_cnt += 1;
                }
            }

            let mut final_trash = ((1u32 << final_avail) - 1) & !final_bits;
            if count == 4 {
                let avail = early_size + final_avail;
                let target = avail.min(2);
                let mut total = early_cnt + final_cnt;
                while total < target {
                    if final_trash != 0 {
                        let bit = 1u32 << (31 - final_trash.leading_zeros());
                        final_bits |= bit;
                        final_trash &= !bit;
                        final_cnt += 1;
                    } else {
                        let early_trash = early_full & !early_bits;
                        if early_trash != 0 {
                            early_bits |= 1u32 << (31 - early_trash.leading_zeros());
                            early_cnt += 1;
                        }
                    }
                    total += 1;
                }
            }

            while early_bits != 0 && final_trash != 0 {
                let e_bit = 1u32 << (31 - early_bits.leading_zeros());
                let f_bit = 1u32 << (31 - final_trash.leading_zeros());
                early_bits &= !e_bit;
                final_bits |= f_bit;
                final_trash &= !f_bit;
                early_cnt -= 1;
                final_cnt += 1;
            }
        }

        *out = OutputRow {
            used,
            elites: early_bits | (final_bits << early_size),
            bosses,
            early: early_cnt,
            final_cnt,
            total: early_cnt + final_cnt,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += u64::from(row.used)
            + u64::from(row.elites)
            + u64::from(row.bosses)
            + u64::from(row.early)
            + u64::from(row.final_cnt)
            + u64::from(row.total);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("site.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.used,
                row.elites,
                row.bosses,
                row.early,
                row.final_cnt,
                row.total
            )?;
        }
        out.flush()?;
    }
    Ok(())
}

fn main() -> io::Result<()> {
    assert!(std::env::args().len() == 1, "Unexpected arguments");
    println!("START");
    io::stdout().flush()?;
    let start = Instant::now();
    let inputs = load()?;
    let parse_ns = start.elapsed().as_nanos();
    let mut outputs = vec![
        OutputRow {
            used: 1,
            elites: 1,
            bosses: 1,
            early: 1,
            final_cnt: 1,
            total: 1,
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
