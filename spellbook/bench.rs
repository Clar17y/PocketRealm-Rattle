//! Safe Rust benchmark worker for monster prefix stats and ordered spellbook.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 20_000;
const MAX_SPELLS: usize = 128;
const MAX_OUT_SPELLS: usize = 178;

// Prefix multipliers indexed by k (0..10):
// [hp, accuracy, defence, magic_defence, evasion, damage_min, damage_max, xp_reward, drop]
const MULT: [[f64; 9]; 11] = [
    [1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
    [0.6, 0.8, 0.7, 0.7, 1.0, 0.7, 0.7, 0.6, 0.8],
    [0.8, 1.0, 0.5, 0.5, 0.5, 1.0, 1.0, 0.9, 1.0],
    [1.5, 1.0, 1.3, 1.3, 1.0, 1.1, 1.1, 1.3, 1.2],
    [2.0, 1.0, 1.2, 1.2, 0.5, 1.3, 1.3, 1.6, 1.3],
    [0.8, 1.0, 0.8, 0.8, 2.0, 0.95, 0.95, 1.2, 1.0],
    [1.2, 1.4, 0.9, 0.9, 1.0, 1.4, 1.4, 1.4, 1.2],
    [1.0, 0.8, 0.8, 1.3, 1.0, 0.8, 0.8, 1.5, 1.3],
    [1.1, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.3, 1.2],
    [1.5, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 2.0, 2.0],
    [0.7, 1.0, 0.5, 1.5, 3.0, 0.6, 0.6, 1.7, 1.5],
];

#[derive(Clone, Copy)]
struct InputRow {
    k: u32,
    stats: [u32; 10],
    n: u32,
    spells: [(u32, u32); MAX_SPELLS],
}

impl Default for InputRow {
    fn default() -> Self {
        Self {
            k: 0,
            stats: [0; 10],
            n: 0,
            spells: [(0, 0); MAX_SPELLS],
        }
    }
}

#[derive(Clone, Copy)]
struct OutputRow {
    stats: [u32; 10],
    drop_mult: f64,
    count: u32,
    flag: u32,
    spells: [(u32, u32, u32); MAX_OUT_SPELLS],
}

fn parse_u32_digits(data: &[u8], at: &mut usize) -> u32 {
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
        *at > start && *at < data.len() && !(data[start] == b'0' && *at - start > 1),
        "Malformed TSV"
    );
    n as u32
}

fn parse_u32(data: &[u8], at: &mut usize, delimiter: u8) -> u32 {
    let n = parse_u32_digits(data, at);
    assert!(data[*at] == delimiter, "Malformed TSV");
    *at += 1;
    n
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("list.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        let k = parse_u32(&data, &mut at, b'\t');
        assert!(k <= 10, "Prefix code out of bounds: {k}");
        row.k = k;

        for f in 0..10 {
            let val = parse_u32(&data, &mut at, b'\t');
            let max = if f == 8 { 1 } else { 1_000_000 };
            assert!(val <= max, "Stat {f} out of bounds: {val}");
            row.stats[f] = val;
        }

        let n = parse_u32_digits(&data, &mut at);
        assert!(n <= MAX_SPELLS as u32, "Spell count out of bounds: {n}");
        let n_delim = if n == 0 { b'\n' } else { b'\t' };
        assert!(data[at] == n_delim, "Malformed TSV");
        at += 1;
        row.n = n;

        for s in 0..(n as usize) {
            let round = parse_u32(&data, &mut at, b'\t');
            let delim = if s + 1 == n as usize { b'\n' } else { b'\t' };
            let damage = parse_u32(&data, &mut at, delim);
            assert!(
                round <= 1_000_000 && damage <= 1_000_000,
                "Spell {s} out of bounds"
            );
            row.spells[s] = (round, damage);
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn scale_stat(val: u32, mult: f64, min_val: u32) -> u32 {
    let scaled = (f64::from(val) * mult).floor() as u32;
    scaled.max(min_val)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    let mut base_key = [0u32; MAX_SPELLS];
    let mut base_dmg = [0u32; MAX_SPELLS];

    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let k = inp.k as usize;
        let n = inp.n as usize;

        if k == 0 {
            out.stats = inp.stats;
            out.drop_mult = 1.0;
            out.count = inp.n;
            out.flag = 1;
            for s in 0..n {
                let (round, dmg) = inp.spells[s];
                out.spells[s] = (round, (s + 1) as u32, dmg);
            }
            continue;
        }

        let m = &MULT[k];
        let hp = scale_stat(inp.stats[0], m[0], 1);
        let acc = scale_stat(inp.stats[1], m[1], 0);
        let def = scale_stat(inp.stats[2], m[2], 0);
        let mdef = scale_stat(inp.stats[3], m[3], 0);
        let eva = scale_stat(inp.stats[4], m[4], 0);
        let dmin = scale_stat(inp.stats[5], m[5], 1);
        let mut dmax = scale_stat(inp.stats[6], m[6], 1);
        if dmax < dmin {
            dmax = dmin;
        }
        let xp = scale_stat(inp.stats[7], m[7], 1);
        let mflag = if k == 7 || k == 10 { 1 } else { inp.stats[8] };

        out.stats = [hp, acc, def, mdef, eva, dmin, dmax, xp, mflag, inp.stats[9]];
        out.drop_mult = m[8];

        // Filter non-positive rounds and insertion-sort base spells by (round, source).
        let mut b_len = 0usize;
        for s in 0..n {
            let (round, dmg) = inp.spells[s];
            if round == 0 {
                continue;
            }
            let key = (round << 8) | ((s + 1) as u32);
            let mut j = b_len;
            while j > 0 && base_key[j - 1] > key {
                base_key[j] = base_key[j - 1];
                base_dmg[j] = base_dmg[j - 1];
                j -= 1;
            }
            base_key[j] = key;
            base_dmg[j] = dmg;
            b_len += 1;
        }

        // Deduplicate base spells by round, keeping the earliest source.
        let mut u_len = 0usize;
        let mut prev_round = 0u32;
        for j in 0..b_len {
            let key = base_key[j];
            let round = key >> 8;
            if round != prev_round {
                base_key[u_len] = key;
                base_dmg[u_len] = base_dmg[j];
                prev_round = round;
                u_len += 1;
            }
        }

        let (g_start, g_step, g_dmg) = match k {
            7 => (
                3u32,
                3u32,
                ((f64::from((dmin + dmax) / 2) * 1.2).floor() as u32).max(1),
            ),
            8 => (
                2u32,
                4u32,
                ((f64::from(dmax) * 0.9).floor() as u32).max(1),
            ),
            10 => (
                2u32,
                2u32,
                ((f64::from((dmin + dmax) / 2) * 0.8).floor() as u32).max(1),
            ),
            _ => (101u32, 0u32, 0u32),
        };

        let mut count = 0usize;
        let mut g_round = g_start;
        let mut bi = 0usize;

        while g_round <= 100 && bi < u_len {
            let key = base_key[bi];
            let b_round = key >> 8;
            if g_round <= b_round {
                out.spells[count] = (g_round, 0, g_dmg);
                count += 1;
                if g_round == b_round {
                    bi += 1;
                }
                g_round += g_step;
            } else {
                out.spells[count] = (b_round, key & 0xff, base_dmg[bi]);
                count += 1;
                bi += 1;
            }
        }

        while g_round <= 100 {
            out.spells[count] = (g_round, 0, g_dmg);
            count += 1;
            g_round += g_step;
        }

        while bi < u_len {
            let key = base_key[bi];
            out.spells[count] = (key >> 8, key & 0xff, base_dmg[bi]);
            count += 1;
            bi += 1;
        }

        out.count = count as u32;
        out.flag = 1;
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        for &s in &row.stats {
            sum += u64::from(s);
        }
        let drop_bits = row.drop_mult.to_bits();
        sum += (drop_bits >> 32) ^ (drop_bits & 0xffff_ffff);
        sum += u64::from(row.count) + u64::from(row.flag);
        for &(round, source, dmg) in &row.spells[..(row.count as usize)] {
            sum += u64::from(round) + u64::from(source) + u64::from(dmg);
        }
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("list.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            write!(out, "{}", i + 1)?;
            for &s in &row.stats {
                write!(out, "\t{s}")?;
            }
            write!(
                out,
                "\t{}\t{}\t{}",
                row.drop_mult.to_bits(),
                row.count,
                row.flag
            )?;
            for &(round, source, dmg) in &row.spells[..(row.count as usize)] {
                write!(out, "\t{round}\t{source}\t{dmg}")?;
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
    let mut outputs = vec![
        OutputRow {
            stats: [u32::MAX; 10],
            drop_mult: -1.0,
            count: u32::MAX,
            flag: u32::MAX,
            spells: [(u32::MAX, u32::MAX, u32::MAX); MAX_OUT_SPELLS],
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
