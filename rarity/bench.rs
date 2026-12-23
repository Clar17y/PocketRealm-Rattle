//! Safe Rust benchmark worker for the numeric forge transaction projection.
use std::env;
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 200_000;
const MAX_DRAW_BITS: u64 = 4_607_182_418_800_017_407;

const U32_BOUNDS: [(u32, u32); 7] = [
    (0, 4),         // k
    (0, 1_000_000), // luck
    (0, 100),       // skill
    (0, 100),       // need
    (0, 1),         // known
    (0, 1_000),     // buff
    (0, 1),         // protected
];

const UPGRADE_COST: [u32; 5] = [100, 250, 500, 1000, 0];
const REROLL_COST: [u32; 5] = [0, 75, 150, 300, 600];
const BASE_CHANCE: [f64; 5] = [0.60, 0.35, 0.15, 0.05, 0.0];

#[derive(Clone, Copy, Default)]
struct InputRow {
    k: u32,
    luck: u32,
    skill: u32,
    need: u32,
    known: u32,
    buff: u32,
    protection: u32,
    draw: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    slots: u32,
    next: u32,
    upgrade: u32,
    reroll: u32,
    price: u32,
    chance: f64,
    adjusted: f64,
    status: u32,
    after: u32,
    sacrifice: u32,
    draws: u32,
    consumed: u32,
    reported: u32,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            slots: u32::MAX,
            next: u32::MAX,
            upgrade: u32::MAX,
            reroll: u32::MAX,
            price: u32::MAX,
            chance: f64::from_bits(u64::MAX),
            adjusted: f64::from_bits(u64::MAX),
            status: u32::MAX,
            after: u32::MAX,
            sacrifice: u32::MAX,
            draws: u32::MAX,
            consumed: u32::MAX,
            reported: u32::MAX,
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
    let data = fs::read("forge.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.k = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.luck = parse_u32_bounded(&data, &mut at, b'\t', 1);
        row.skill = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.need = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.known = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.buff = parse_u32_bounded(&data, &mut at, b'\t', 5);
        row.protection = parse_u32_bounded(&data, &mut at, b'\t', 6);

        let draw_bits = parse_u64(&data, &mut at, b'\n');
        assert!(draw_bits <= MAX_DRAW_BITS, "drawBits out of bounds: {draw_bits}");
        row.draw = f64::from_bits(draw_bits);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let k = inp.k;
        let idx = k as usize;
        let next = if k < 4 { k + 1 } else { 5 };
        let upgrade = UPGRADE_COST[idx];
        let reroll = REROLL_COST[idx];

        let price = if inp.known != 0 && upgrade != 0 {
            let surplus = inp.skill.saturating_sub(inp.need);
            if surplus >= 5 {
                0
            } else if surplus > 0 {
                (f64::from(upgrade) * (1.0 - f64::from(surplus) * 0.20) + 0.000000001).floor()
                    as u32
            } else {
                upgrade
            }
        } else {
            upgrade
        };

        let chance = if k < 4 {
            let bonus = (f64::from(inp.luck) * 0.001).min(0.1);
            (BASE_CHANCE[idx] + bonus).clamp(0.0, 1.0)
        } else {
            0.0
        };

        let adjusted = if inp.buff != 0 {
            (chance * (f64::from(inp.buff) / 100.0)).min(1.0)
        } else {
            chance
        };

        let status = if k == 4 {
            0
        } else if inp.draw < adjusted {
            1
        } else if inp.protection != 0 {
            2
        } else {
            3
        };

        let after = if status == 3 {
            5
        } else {
            k + u32::from(status == 1)
        };
        let sacrifice = u32::from(status != 0);
        let draws = if status == 1 { 3 } else { sacrifice };
        let consumed = if status != 0 {
            u32::from(inp.buff > 0) + if status == 2 { 2 } else { 0 }
        } else {
            0
        };
        let reported = if status == 0 {
            0
        } else if status == 2 {
            2
        } else if inp.buff != 0 {
            1
        } else {
            2 * inp.protection
        };

        *out = OutputRow {
            slots: k,
            next,
            upgrade,
            reroll,
            price,
            chance,
            adjusted,
            status,
            after,
            sacrifice,
            draws,
            consumed,
            reported,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let chance_bits = row.chance.to_bits();
        let adjusted_bits = row.adjusted.to_bits();
        let chance_xor = (chance_bits >> 32) ^ (chance_bits & 0xffff_ffff);
        let adjusted_xor = (adjusted_bits >> 32) ^ (adjusted_bits & 0xffff_ffff);
        sum += u64::from(row.slots)
            + u64::from(row.next)
            + u64::from(row.upgrade)
            + u64::from(row.reroll)
            + u64::from(row.price)
            + chance_xor
            + adjusted_xor
            + u64::from(row.status)
            + u64::from(row.after)
            + u64::from(row.sacrifice)
            + u64::from(row.draws)
            + u64::from(row.consumed)
            + u64::from(row.reported);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("forge.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.slots,
                row.next,
                row.upgrade,
                row.reroll,
                row.price,
                row.chance.to_bits(),
                row.adjusted.to_bits(),
                row.status,
                row.after,
                row.sacrifice,
                row.draws,
                row.consumed,
                row.reported
            )?;
        }
        out.flush()?;
    }
    Ok(())
}

fn main() -> io::Result<()> {
    assert!(env::args_os().len() == 1, "Usage: worker");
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
