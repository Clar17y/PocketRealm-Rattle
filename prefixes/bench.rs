//! Safe Rust benchmark worker for monster prefixes, stats, and generated spell summaries.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 100_000;
const MAX_STAT: u32 = 1_000_000;

const TOTAL_WEIGHT: f64 = 156.0;
const WEIGHTS: [f64; 10] = [100.0, 15.0, 8.0, 8.0, 4.0, 6.0, 5.0, 3.0, 4.0, 1.0];

const HP_RATE: [f64; 11] = [
    100.0 / 100.0, 60.0 / 100.0, 80.0 / 100.0, 150.0 / 100.0, 200.0 / 100.0,
    80.0 / 100.0, 120.0 / 100.0, 100.0 / 100.0, 110.0 / 100.0, 150.0 / 100.0, 70.0 / 100.0,
];
const ACC_RATE: [f64; 11] = [
    100.0 / 100.0, 80.0 / 100.0, 100.0 / 100.0, 100.0 / 100.0, 100.0 / 100.0,
    100.0 / 100.0, 140.0 / 100.0, 80.0 / 100.0, 100.0 / 100.0, 130.0 / 100.0, 100.0 / 100.0,
];
const DEF_RATE: [f64; 11] = [
    100.0 / 100.0, 70.0 / 100.0, 50.0 / 100.0, 130.0 / 100.0, 120.0 / 100.0,
    80.0 / 100.0, 90.0 / 100.0, 80.0 / 100.0, 100.0 / 100.0, 130.0 / 100.0, 50.0 / 100.0,
];
const MDEF_RATE: [f64; 11] = [
    100.0 / 100.0, 70.0 / 100.0, 50.0 / 100.0, 130.0 / 100.0, 120.0 / 100.0,
    80.0 / 100.0, 90.0 / 100.0, 130.0 / 100.0, 100.0 / 100.0, 130.0 / 100.0, 150.0 / 100.0,
];
const EVA_RATE: [f64; 11] = [
    100.0 / 100.0, 100.0 / 100.0, 50.0 / 100.0, 100.0 / 100.0, 50.0 / 100.0,
    200.0 / 100.0, 100.0 / 100.0, 100.0 / 100.0, 100.0 / 100.0, 130.0 / 100.0, 300.0 / 100.0,
];
const DMG_RATE: [f64; 11] = [
    100.0 / 100.0, 70.0 / 100.0, 100.0 / 100.0, 110.0 / 100.0, 130.0 / 100.0,
    95.0 / 100.0, 140.0 / 100.0, 80.0 / 100.0, 100.0 / 100.0, 130.0 / 100.0, 60.0 / 100.0,
];
const XP_RATE: [f64; 11] = [
    100.0 / 100.0, 60.0 / 100.0, 90.0 / 100.0, 130.0 / 100.0, 160.0 / 100.0,
    120.0 / 100.0, 140.0 / 100.0, 150.0 / 100.0, 130.0 / 100.0, 200.0 / 100.0, 170.0 / 100.0,
];
const DROP_RATE: [f64; 11] = [
    100.0 / 100.0, 80.0 / 100.0, 100.0 / 100.0, 120.0 / 100.0, 130.0 / 100.0,
    100.0 / 100.0, 120.0 / 100.0, 130.0 / 100.0, 120.0 / 100.0, 200.0 / 100.0, 150.0 / 100.0,
];

const SPELL_START: [u32; 11] = [0, 0, 0, 0, 0, 0, 0, 3, 2, 0, 2];
const SPELL_INTERVAL: [u32; 11] = [0, 0, 0, 0, 0, 0, 0, 3, 4, 0, 2];
const SPELL_IS_MAX: [bool; 11] = [false, false, false, false, false, false, false, false, true, false, false];
const SPELL_RATE: [f64; 11] = [
    0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
    120.0 / 100.0, 90.0 / 100.0, 0.0, 80.0 / 100.0,
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    draw: f64,
    hp: u32,
    accuracy: u32,
    defence: u32,
    magic_defence: u32,
    evasion: u32,
    damage_min: u32,
    damage_max: u32,
    xp_reward: u32,
    magic: u32,
}

#[derive(Clone, Copy)]
struct OutputRow {
    k: u32,
    hp: u32,
    accuracy: u32,
    defence: u32,
    magic_defence: u32,
    evasion: u32,
    damage_min: u32,
    damage_max: u32,
    xp_reward: u32,
    magic: u32,
    drop: f64,
    count: u32,
    first: u32,
    last: u32,
    spell_damage: u32,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, max: u32) -> u32 {
    let raw = parse_u64(data, at, delimiter);
    assert!(raw <= u64::from(max), "Field out of bounds: {raw}");
    raw as u32
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("stats.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let draw_bits = parse_u64(&data, &mut at, b'\t');
        let draw = f64::from_bits(draw_bits);
        assert!(
            draw.is_finite() && draw >= 0.0 && draw < 1.0,
            "Draw out of [0,1): {draw}"
        );

        row.draw = draw;
        row.hp = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.accuracy = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.defence = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.magic_defence = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.evasion = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.damage_min = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.damage_max = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.xp_reward = parse_u32_bounded(&data, &mut at, b'\t', MAX_STAT);
        row.magic = parse_u32_bounded(&data, &mut at, b'\n', 1);
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn scale_stat(raw: u32, factor: f64, min_val: u32) -> u32 {
    ((f64::from(raw) * factor).floor() as u32).max(min_val)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let mut rem = inp.draw * TOTAL_WEIGHT;
        let mut k = 10usize;
        for (j, &w) in WEIGHTS.iter().enumerate() {
            rem -= w;
            if rem < 0.0 {
                k = j;
                break;
            }
        }

        if k == 0 {
            *out = OutputRow {
                k: 0,
                hp: inp.hp,
                accuracy: inp.accuracy,
                defence: inp.defence,
                magic_defence: inp.magic_defence,
                evasion: inp.evasion,
                damage_min: inp.damage_min,
                damage_max: inp.damage_max,
                xp_reward: inp.xp_reward,
                magic: inp.magic,
                drop: 1.0,
                count: 0,
                first: 0,
                last: 0,
                spell_damage: 0,
            };
            continue;
        }

        let hp = scale_stat(inp.hp, HP_RATE[k], 1);
        let accuracy = scale_stat(inp.accuracy, ACC_RATE[k], 0);
        let defence = scale_stat(inp.defence, DEF_RATE[k], 0);
        let magic_defence = scale_stat(inp.magic_defence, MDEF_RATE[k], 0);
        let evasion = scale_stat(inp.evasion, EVA_RATE[k], 0);
        let d_rate = DMG_RATE[k];
        let damage_min = scale_stat(inp.damage_min, d_rate, 1);
        let damage_max = scale_stat(inp.damage_max, d_rate, 1).max(damage_min);
        let xp_reward = scale_stat(inp.xp_reward, XP_RATE[k], 1);
        let magic = if k == 7 || k == 10 { 1 } else { inp.magic };

        let start = SPELL_START[k];
        let (count, first, last, spell_damage) = if start != 0 {
            let interval = SPELL_INTERVAL[k];
            let count = 1 + (100 - start) / interval;
            let first = start;
            let last = start + (count - 1) * interval;
            let base = if SPELL_IS_MAX[k] {
                damage_max
            } else {
                (damage_min + damage_max) / 2
            };
            let spell_damage = scale_stat(base, SPELL_RATE[k], 1);
            (count, first, last, spell_damage)
        } else {
            (0, 0, 0, 0)
        };

        *out = OutputRow {
            k: k as u32,
            hp,
            accuracy,
            defence,
            magic_defence,
            evasion,
            damage_min,
            damage_max,
            xp_reward,
            magic,
            drop: DROP_RATE[k],
            count,
            first,
            last,
            spell_damage,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        let drop_bits = row.drop.to_bits();
        let drop_xor = (drop_bits >> 32) ^ (drop_bits & 0xffff_ffff);
        sum += u64::from(row.k)
            + u64::from(row.hp)
            + u64::from(row.accuracy)
            + u64::from(row.defence)
            + u64::from(row.magic_defence)
            + u64::from(row.evasion)
            + u64::from(row.damage_min)
            + u64::from(row.damage_max)
            + u64::from(row.xp_reward)
            + u64::from(row.magic)
            + u64::from(row.count)
            + u64::from(row.first)
            + u64::from(row.last)
            + u64::from(row.spell_damage)
            + drop_xor;
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("stats.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.k,
                row.hp,
                row.accuracy,
                row.defence,
                row.magic_defence,
                row.evasion,
                row.damage_min,
                row.damage_max,
                row.xp_reward,
                row.magic,
                row.drop.to_bits(),
                row.count,
                row.first,
                row.last,
                row.spell_damage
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
            k: 1,
            hp: 1,
            accuracy: 1,
            defence: 1,
            magic_defence: 1,
            evasion: 1,
            damage_min: 1,
            damage_max: 1,
            xp_reward: 1,
            magic: 1,
            drop: -1.0,
            count: 1,
            first: 1,
            last: 1,
            spell_damage: 1,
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
