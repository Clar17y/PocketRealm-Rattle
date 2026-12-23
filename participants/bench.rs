//! Safe Rust benchmark worker for whole-party action selection.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 20_000;
const MAX_MEMBERS: u32 = 32;
const MAX_SLOTS: u32 = 64;
const MAX_EFFECTS: u32 = 64;
const MAX_STAT: u32 = 1_000_000;
const MAX_EFFECT_MASK: u32 = 511;

#[derive(Clone, Copy)]
struct Actor {
    stats: [u32; 7],
    old: [u32; 7],
    slot_offset: usize,
    slot_count: usize,
    effect_offset: usize,
    effect_count: usize,
}

struct ParsedData {
    group_sizes: Vec<u32>,
    out_offsets: Vec<usize>,
    out_total: usize,
    actors: Vec<Actor>,
    slots: Vec<[u32; 11]>,
    effects: Vec<u32>,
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

fn parse_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: u32, max: u32, label: &str) -> u32 {
    let v = parse_u32(data, at, delimiter);
    assert!(v >= min && v <= max, "{label} out of bounds: {v}");
    v
}

fn parse_group_size(data: &[u8], at: &mut usize) -> u32 {
    let mut n: u64 = 0;
    const MAX: u64 = MAX_MEMBERS as u64;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("Integer overflow in TSV");
        assert!(n <= MAX, "Group size out of bounds: {n}");
        *at += 1;
    }
    let expected_delim = if n == 0 { b'\n' } else { b'\t' };
    assert!(
        *at > start && *at < data.len() && data[*at] == expected_delim,
        "Malformed TSV"
    );
    *at += 1;
    n as u32
}

fn parse_action_id(data: &[u8], at: &mut usize, delimiter: u8, allow_zero: bool) -> u32 {
    let v = parse_u32(data, at, delimiter);
    if allow_zero {
        assert!(v != 1, "Action ID out of bounds: {v}");
    } else {
        assert!(v >= 2, "Action ID out of bounds: {v}");
    }
    v
}

fn load() -> io::Result<ParsedData> {
    let data = fs::read("party.in")?;
    let mut at = 0usize;

    let mut group_sizes = Vec::with_capacity(ROWS);
    let mut out_offsets = Vec::with_capacity(ROWS);
    let mut actors = Vec::with_capacity(ROWS * 5);
    let mut slots = Vec::with_capacity(ROWS * 20);
    let mut effects = Vec::with_capacity(ROWS * 10);
    let mut out_total = 0usize;

    for i in 0..ROWS {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        let n = parse_group_size(&data, &mut at);
        group_sizes.push(n);
        out_offsets.push(out_total);
        out_total += 1 + 7 * (n as usize);

        for a in 0..n {
            let stats = [
                parse_bounded(&data, &mut at, b'\t', 1, u32::MAX, "round"),
                parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "hp"),
                parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "max_hp"),
                parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "stamina"),
                parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "max_stamina"),
                parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "mana"),
                parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "max_mana"),
            ];
            let old = [
                parse_u32(&data, &mut at, b'\t'),
                parse_u32(&data, &mut at, b'\t'),
                parse_u32(&data, &mut at, b'\t'),
                parse_u32(&data, &mut at, b'\t'),
                parse_u32(&data, &mut at, b'\t'),
                parse_u32(&data, &mut at, b'\t'),
                parse_u32(&data, &mut at, b'\t'),
            ];
            let sc = parse_bounded(&data, &mut at, b'\t', 1, MAX_SLOTS, "slot_count") as usize;
            let ec = parse_bounded(&data, &mut at, b'\t', 0, MAX_EFFECTS, "effect_count") as usize;

            let slot_offset = slots.len();
            let effect_offset = effects.len();
            let last_actor = a + 1 == n;

            for s in 0..sc {
                let last_delim = if last_actor && ec == 0 && s + 1 == sc {
                    b'\n'
                } else {
                    b'\t'
                };
                let slot = [
                    parse_bounded(&data, &mut at, b'\t', 0, 8, "condition"),
                    parse_bounded(&data, &mut at, b'\t', 0, 2, "resource"),
                    parse_bounded(&data, &mut at, b'\t', 0, 100, "threshold"),
                    parse_action_id(&data, &mut at, b'\t', false),
                    parse_bounded(&data, &mut at, b'\t', 0, 2, "base_family"),
                    parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "base_stamina"),
                    parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "base_mana"),
                    parse_action_id(&data, &mut at, b'\t', true),
                    parse_bounded(&data, &mut at, b'\t', 0, 2, "then_family"),
                    parse_bounded(&data, &mut at, b'\t', 0, MAX_STAT, "then_stamina"),
                    parse_bounded(&data, &mut at, last_delim, 0, MAX_STAT, "then_mana"),
                ];
                slots.push(slot);
            }

            for e in 0..ec {
                let delim = if last_actor && e + 1 == ec { b'\n' } else { b'\t' };
                effects.push(parse_bounded(&data, &mut at, delim, 0, MAX_EFFECT_MASK, "effect_mask"));
            }

            actors.push(Actor {
                stats,
                old,
                slot_offset,
                slot_count: sc,
                effect_offset,
                effect_count: ec,
            });
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");

    Ok(ParsedData {
        group_sizes,
        out_offsets,
        out_total,
        actors,
        slots,
        effects,
    })
}

#[inline]
fn eval_condition(
    kind: u32,
    resource: u32,
    threshold: u32,
    stats: &[u32; 7],
    effects: &[u32],
) -> bool {
    match kind {
        0 => false,
        1 | 2 => {
            let (cur, max) = match resource {
                1 => (stats[3], stats[4]),
                2 => (stats[5], stats[6]),
                _ => (stats[1], stats[2]),
            };
            let pct = if max == 0 {
                0.0
            } else {
                (f64::from(cur) / f64::from(max)) * 100.0
            };
            let thr = f64::from(threshold);
            if kind == 1 {
                pct < thr
            } else {
                pct > thr
            }
        }
        3 | 5 => {
            let found = effects.iter().any(|&m| (m & 7) == 7);
            if kind == 3 { found } else { !found }
        }
        4 | 6 => {
            let found = effects.iter().any(|&m| (m & 3) == 3);
            if kind == 4 { found } else { !found }
        }
        7 => effects.iter().any(|&m| {
            if (m & 1) == 0 {
                return false;
            }
            let stat_debuff = (m & 8) != 0 && (m & 16) == 0 && (m & 128) == 0;
            let magic_dot = (m & 384) == 384;
            stat_debuff || magic_dot
        }),
        8 => effects.iter().any(|&m| (m & 385) == 385),
        _ => false,
    }
}

fn run(parsed: &ParsedData, outputs: &mut [u32]) {
    let mut actor_idx = 0usize;
    for (&n, &out_base) in parsed.group_sizes.iter().zip(parsed.out_offsets.iter()) {
        let mut out = out_base;
        outputs[out] = n;
        out += 1;

        for _ in 0..n {
            let actor = &parsed.actors[actor_idx];
            actor_idx += 1;

            if actor.stats[1] == 0 {
                outputs[out..out + 7].copy_from_slice(&actor.old);
                out += 7;
                continue;
            }

            let slot_idx = ((actor.stats[0] - 1) as usize) % actor.slot_count;
            let slot = &parsed.slots[actor.slot_offset + slot_idx];
            let effs = &parsed.effects[actor.effect_offset..actor.effect_offset + actor.effect_count];

            let pinned = effs.iter().any(|&m| (m & 97) == 97);

            let kind = slot[0];
            let then_id = slot[7];
            let cond_true = kind != 0
                && eval_condition(kind, slot[1], slot[2], &actor.stats, effs);
            let use_then = cond_true && then_id != 0;

            let (int_id, int_fam, int_stam, int_mana) = if use_then {
                (then_id, slot[8], slot[9], slot[10])
            } else {
                (slot[3], slot[4], slot[5], slot[6])
            };
            let int_def = if int_fam == 0 { 1 } else { int_id };

            if pinned {
                outputs[out] = 1;
                outputs[out + 1] = 0;
                outputs[out + 2] = 1;
                outputs[out + 3] = int_id;
                outputs[out + 4] = int_def;
                outputs[out + 5] = 0;
                outputs[out + 6] = 0;
                out += 7;
                continue;
            }

            let stamina = actor.stats[3];
            let mana = actor.stats[5];
            let affordable = int_fam != 0 && mana >= int_mana && (int_fam == 2 || stamina >= int_stam);

            if !affordable {
                let reason = if int_fam == 0 {
                    4
                } else {
                    (if stamina < int_stam { 1 } else { 0 })
                        + (if mana < int_mana { 2 } else { 0 })
                };
                outputs[out] = 1;
                outputs[out + 1] = 1;
                outputs[out + 2] = 1;
                outputs[out + 3] = int_id;
                outputs[out + 4] = int_def;
                outputs[out + 5] = reason;
                outputs[out + 6] = 0;
                out += 7;
                continue;
            }

            let mut alt_id = 0u32;
            if kind != 0 && then_id != 0 {
                let (other_id, other_fam, other_stam, other_mana) = if use_then {
                    (slot[3], slot[4], slot[5], slot[6])
                } else {
                    (then_id, slot[8], slot[9], slot[10])
                };
                if other_fam != 0 && mana >= other_mana && (other_fam == 2 || stamina >= other_stam) {
                    alt_id = other_id;
                }
            }

            outputs[out] = int_id;
            outputs[out + 1] = 0;
            outputs[out + 2] = int_id;
            outputs[out + 3] = int_id;
            outputs[out + 4] = int_id;
            outputs[out + 5] = 0;
            outputs[out + 6] = alt_id;
            out += 7;
        }
    }
}

fn checksum(outputs: &[u32]) -> u64 {
    outputs.iter().map(|&x| u64::from(x)).sum()
}

fn dump(parsed: &ParsedData, outputs: &[u32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("party.rust.tsv")?);
        for i in 0..ROWS {
            let n = parsed.group_sizes[i] as usize;
            let base = parsed.out_offsets[i];
            let len = 1 + 7 * n;
            write!(out, "{}", i + 1)?;
            for &val in &outputs[base..base + len] {
                write!(out, "\t{val}")?;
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
    let parsed = load()?;
    let parse_ns = start.elapsed().as_nanos();
    let mut outputs = vec![u32::MAX; parsed.out_total];
    println!("READY {}", parse_ns);
    io::stdout().flush()?;

    for command in io::stdin().lines() {
        let command = command?;
        match command.as_str() {
            "RUN" => {
                let begin = Instant::now();
                run(&parsed, &mut outputs);
                let elapsed_ns = begin.elapsed().as_nanos();
                println!("RESULT {} {}", elapsed_ns, checksum(&outputs));
            }
            "DUMP" => {
                dump(&parsed, &outputs)?;
                println!("DUMPED");
            }
            "QUIT" => break,
            _ => panic!("Unknown benchmark command"),
        }
        io::stdout().flush()?;
    }

    Ok(())
}
