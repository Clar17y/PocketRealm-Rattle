//! Safe Rust benchmark worker for the linked world boss round resolver.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 24_000;
const HEADER_LEN: usize = 10;
const MEMBER_OUT_LEN: usize = 18;
const ONE_BITS: u64 = 0x3ff0_0000_0000_0000;

const GROUP_BOUNDS: [(u32, u32); 5] = [
    (1, 8),         // n
    (1, 1_000_000), // round
    (1, 10_000),    // bossHp
    (0, 8),         // bossCode
    (1, 100),       // bossRaw
];

const MEMBER_BOUNDS: [(u32, u32); 14] = [
    (0, 1000),          // hp
    (0, 100),           // stamina
    (0, 100),           // mana
    (0, 13),            // choice
    (0, 200),           // physicalDef
    (0, 200),           // magicDef
    (0, 1),             // playerMagic
    (0, 9),             // manual (further bounded by n + 1)
    (0, 1_000_000_000), // threatHalf
    (0, 3),             // timer
    (1, 20),            // die
    (0, 0),             // hitDrawBits (parsed as u64)
    (1, 1000),          // attackRaw
    (0, 1),             // crit
];

const STAMINA_COST: [i32; 14] = [0, 20, 0, 35, 35, 0, 0, 0, 20, 15, 25, 0, 45, 5];
const MANA_COST: [i32; 14] = [0, 0, 15, 0, 0, 30, 35, 20, 0, 10, 15, 0, 0, 0];
const ATK_MULT: [f64; 14] = [0.0, 1.0, 1.2, 1.8, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.5, 0.0];

const BOSS_IS_ATTACK: [bool; 9] = [true, true, true, true, true, true, false, false, false];
const BOSS_IS_MAGIC: [bool; 9] = [false, true, false, true, true, false, false, false, false];
const BOSS_IS_AOE: [bool; 9] = [false, false, true, true, false, true, false, false, false];
const BOSS_FACTOR: [u32; 9] = [1, 1, 2, 2, 0, 0, 0, 0, 0];

#[derive(Clone, Copy, Default)]
struct GroupRow {
    n: usize,
    round: u32,
    boss_hp: i32,
    boss_code: usize,
    boss_raw: u32,
    member_start: usize,
    out_start: usize,
}

#[derive(Clone, Copy, Default)]
struct MemberInput {
    hp: i32,
    stamina: i32,
    mana: i32,
    choice: usize,
    physical_def: i32,
    magic_def: i32,
    player_magic: u32,
    manual: usize,
    threat_half: u32,
    timer: u32,
    die: u32,
    hit_draw: f64,
    attack_raw: u32,
    crit: u32,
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

fn parse_u32_bounded(data: &[u8], at: &mut usize, delimiter: u8, min: u32, max: u32) -> u32 {
    let raw = parse_u64(data, at, delimiter);
    assert!(
        raw >= u64::from(min) && raw <= u64::from(max),
        "Field out of bounds: {raw}"
    );
    raw as u32
}

struct ParsedInputs {
    groups: Vec<GroupRow>,
    members: Vec<MemberInput>,
    total_out: usize,
}

fn load() -> io::Result<ParsedInputs> {
    let data = fs::read("round.in")?;
    let mut groups = Vec::with_capacity(ROWS);
    let mut members = Vec::with_capacity(ROWS * 4);
    let mut total_out = 0usize;
    let mut at = 0usize;

    for i in 0..ROWS {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let n = parse_u32_bounded(&data, &mut at, b'\t', GROUP_BOUNDS[0].0, GROUP_BOUNDS[0].1)
            as usize;
        let round =
            parse_u32_bounded(&data, &mut at, b'\t', GROUP_BOUNDS[1].0, GROUP_BOUNDS[1].1);
        let boss_hp =
            parse_u32_bounded(&data, &mut at, b'\t', GROUP_BOUNDS[2].0, GROUP_BOUNDS[2].1) as i32;
        let boss_code =
            parse_u32_bounded(&data, &mut at, b'\t', GROUP_BOUNDS[3].0, GROUP_BOUNDS[3].1)
                as usize;
        let boss_raw =
            parse_u32_bounded(&data, &mut at, b'\t', GROUP_BOUNDS[4].0, GROUP_BOUNDS[4].1);

        let member_start = members.len();
        let out_start = total_out;
        total_out += HEADER_LEN + n * MEMBER_OUT_LEN;

        for m in 0..n {
            let hp =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[0].0, MEMBER_BOUNDS[0].1)
                    as i32;
            let stamina =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[1].0, MEMBER_BOUNDS[1].1)
                    as i32;
            let mana =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[2].0, MEMBER_BOUNDS[2].1)
                    as i32;
            let choice =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[3].0, MEMBER_BOUNDS[3].1)
                    as usize;
            let physical_def =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[4].0, MEMBER_BOUNDS[4].1)
                    as i32;
            let magic_def =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[5].0, MEMBER_BOUNDS[5].1)
                    as i32;
            let player_magic =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[6].0, MEMBER_BOUNDS[6].1);
            let manual =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[7].0, (n + 1) as u32)
                    as usize;
            let threat_half =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[8].0, MEMBER_BOUNDS[8].1);
            let timer =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[9].0, MEMBER_BOUNDS[9].1);
            let die =
                parse_u32_bounded(&data, &mut at, b'\t', MEMBER_BOUNDS[10].0, MEMBER_BOUNDS[10].1);

            let bits = parse_u64(&data, &mut at, b'\t');
            assert!(bits < ONE_BITS, "hitDrawBits out of [0, 1) range: {bits}");
            let hit_draw = f64::from_bits(bits);

            let attack_raw = parse_u32_bounded(
                &data,
                &mut at,
                b'\t',
                MEMBER_BOUNDS[12].0,
                MEMBER_BOUNDS[12].1,
            );
            let crit_delim = if m + 1 == n { b'\n' } else { b'\t' };
            let crit = parse_u32_bounded(
                &data,
                &mut at,
                crit_delim,
                MEMBER_BOUNDS[13].0,
                MEMBER_BOUNDS[13].1,
            );

            members.push(MemberInput {
                hp,
                stamina,
                mana,
                choice,
                physical_def,
                magic_def,
                player_magic,
                manual,
                threat_half,
                timer,
                die,
                hit_draw,
                attack_raw,
                crit,
            });
        }

        groups.push(GroupRow {
            n,
            round,
            boss_hp,
            boss_code,
            boss_raw,
            member_start,
            out_start,
        });
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(ParsedInputs {
        groups,
        members,
        total_out,
    })
}

fn run(parsed: &ParsedInputs, outputs: &mut [u32]) {
    let mut alive_entry = [false; 8];
    let mut action = [0usize; 8];
    let mut exhausted = [0u32; 8];
    let mut hit_arr = [0u32; 8];
    let mut crit_arr = [0u32; 8];
    let mut dmg_dealt = [0u32; 8];
    let mut heal_done = [0u32; 8];
    let mut dmg_taken = [0u32; 8];
    let mut dmg_absorbed = [0u32; 8];
    let mut hp_after = [0i32; 8];
    let mut threat_half = [0u32; 8];
    let mut timer = [0u32; 8];
    let mut targeted = [0u32; 8];
    let mut eff_count = [0u32; 8];
    let mut eff_def = [0i32; 8];

    for g in &parsed.groups {
        let n = g.n;
        let ms = g.member_start;
        let slice = &parsed.members[ms..ms + n];

        let mut boss_hp = g.boss_hp;
        let mut die_calls = 0u32;
        let mut hit_calls = 0u32;
        let mut player_dmg_calls = 0u32;
        let mut crit_calls = 0u32;
        let mut boss_dmg_calls = 0u32;
        let mut ordinal = 0usize;

        // Phase 0: initialization and action selection
        for i in 0..n {
            let m = &slice[i];
            let alive = m.hp > 0;
            alive_entry[i] = alive;
            hp_after[i] = m.hp;
            threat_half[i] = m.threat_half;
            timer[i] = m.timer;
            hit_arr[i] = 0;
            crit_arr[i] = 0;
            dmg_dealt[i] = 0;
            heal_done[i] = 0;
            dmg_taken[i] = 0;
            dmg_absorbed[i] = 0;
            targeted[i] = 0;
            eff_count[i] = 0;
            eff_def[i] = 0;

            if !alive {
                action[i] = 0;
                exhausted[i] = 0;
            } else if m.choice == 11 {
                action[i] = 0;
                exhausted[i] = 1;
            } else {
                let stam_ok = m.stamina >= STAMINA_COST[m.choice];
                let mana_ok = m.mana >= MANA_COST[m.choice];
                if stam_ok && mana_ok {
                    action[i] = m.choice;
                    exhausted[i] = 0;
                } else {
                    action[i] = 0;
                    exhausted[i] = 1;
                }
            }
        }

        // Phase 1a: apply taunts
        for i in 0..n {
            if alive_entry[i] && action[i] == 8 {
                timer[i] = 2;
                threat_half[i] += 1000;
            }
        }

        // Phase 1b: resolve all executed player attacks
        for i in 0..n {
            if !alive_entry[i] {
                continue;
            }
            let act = action[i];
            if act != 1 && act != 2 && act != 3 && act != 12 {
                continue;
            }

            let ord = &slice[ordinal];
            ordinal += 1;
            die_calls += 1;

            let is_hit = if ord.die == 1 {
                false
            } else if ord.die == 20 {
                true
            } else {
                hit_calls += 1;
                ord.hit_draw < 0.5
            };

            if is_hit {
                hit_arr[i] = 1;
                player_dmg_calls += 1;
                crit_calls += 1;

                let scaled = (f64::from(ord.attack_raw) * ATK_MULT[act]).floor();
                let post_crit = if ord.crit != 0 {
                    crit_arr[i] = 1;
                    (scaled * 1.5).floor()
                } else {
                    scaled
                };

                let is_magic = act == 2 || slice[i].player_magic != 0;
                let boss_def = if is_magic { 50.0 } else { 20.0 };
                let reduction = boss_def / (boss_def + 100.0);
                let mitigated = (post_crit * (1.0 - reduction)).floor() as i32;
                let final_dmg = if mitigated < 1 { 1 } else { mitigated };

                dmg_dealt[i] = final_dmg as u32;
                boss_hp -= final_dmg;
                threat_half[i] += 2 * (final_dmg as u32);
            }
        }

        if boss_hp < 0 {
            boss_hp = 0;
        }
        let boss_defeated = if boss_hp == 0 { 1u32 } else { 0u32 };

        // Phase 2a: healing in participant order
        for i in 0..n {
            if !alive_entry[i] {
                continue;
            }
            let act = action[i];
            if act != 6 && act != 7 {
                continue;
            }

            let target = if act == 6 {
                let manual = slice[i].manual;
                if manual >= 1 && manual <= n && alive_entry[manual - 1] {
                    manual - 1
                } else {
                    let mut best_idx = None;
                    let mut best_hp = 1_000_001i32;
                    for j in 0..n {
                        if j != i && hp_after[j] > 0 && hp_after[j] < best_hp {
                            best_hp = hp_after[j];
                            best_idx = Some(j);
                        }
                    }
                    best_idx.unwrap_or(i)
                }
            } else {
                i
            };

            let raw_heal = if act == 6 {
                (0.3_f64 * 1000.0_f64).floor() as i32
            } else {
                (0.2_f64 * 1000.0_f64).floor() as i32
            };
            let before = hp_after[target];
            let after = (before + raw_heal).min(1000);
            let actual_heal = (after - before) as u32;
            hp_after[target] = after;
            heal_done[i] = actual_heal;
            threat_half[i] += actual_heal;
        }

        // Phase 2b: fortify & rally
        for i in 0..n {
            if !alive_entry[i] {
                continue;
            }
            if action[i] == 9 {
                eff_count[i] += 1;
                eff_def[i] += 30;
            } else if action[i] == 10 {
                for j in 0..n {
                    if hp_after[j] > 0 {
                        eff_count[j] += 1;
                        eff_def[j] += 15;
                    }
                }
            }
        }

        // Phase 3: boss action
        let mut holder: Option<usize> = None;
        let mut holder_taunt = -1i32;
        let mut holder_threat = 0u32;
        for i in 0..n {
            if hp_after[i] <= 0 {
                continue;
            }
            let is_taunt = if timer[i] > 0 { 1i32 } else { 0i32 };
            let thr = threat_half[i];
            if is_taunt > holder_taunt || (is_taunt == holder_taunt && (holder.is_none() || thr > holder_threat)) {
                holder_taunt = is_taunt;
                holder_threat = thr;
                holder = Some(i);
            }
        }

        let mut target_count = 0u32;
        if boss_defeated == 0 {
            if g.boss_code == 6 {
                boss_hp = (boss_hp + 500).min(10_000);
            } else if BOSS_IS_ATTACK[g.boss_code] {
                let is_magic = BOSS_IS_MAGIC[g.boss_code];
                let is_aoe = BOSS_IS_AOE[g.boss_code];
                let factor = BOSS_FACTOR[g.boss_code];

                let (start_idx, end_idx) = if is_aoe {
                    (0, n)
                } else if let Some(h) = holder {
                    (h, h + 1)
                } else {
                    (0, 0)
                };

                for j in start_idx..end_idx {
                    if hp_after[j] <= 0 {
                        continue;
                    }
                    targeted[j] = 1;
                    target_count += 1;

                    let act = action[j];
                    if (!is_magic && act == 4) || (is_magic && act == 5) {
                        continue;
                    }

                    boss_dmg_calls += 1;
                    let def = if is_magic {
                        f64::from(slice[j].magic_def)
                    } else {
                        f64::from(slice[j].physical_def + eff_def[j])
                    };
                    let reduction = def / (def + 100.0);
                    let factored = f64::from(g.boss_raw * factor);
                    let mitigated = (factored * (1.0 - reduction)).floor() as i32;
                    let mut dmg = if mitigated < 1 { 1 } else { mitigated };
                    if act == 0 {
                        let defended = (f64::from(dmg) * (1.0 - 0.35)).floor() as i32;
                        dmg = if defended < 1 { 1 } else { defended };
                    }

                    dmg_taken[j] = dmg as u32;
                    if holder == Some(j) {
                        dmg_absorbed[j] = dmg as u32;
                    }
                    hp_after[j] = if hp_after[j] > dmg { hp_after[j] - dmg } else { 0 };
                }
            }
        }

        // Phase 4: end of round
        let mut all_dead = 1u32;
        let header_base = g.out_start;
        let mut out_at = header_base + HEADER_LEN;

        for i in 0..n {
            if timer[i] > 0 {
                if timer[i] == 1 {
                    threat_half[i] = threat_half[i].saturating_sub(1000);
                }
                timer[i] -= 1;
            }

            let m = &slice[i];
            let mut stam = m.stamina;
            let mut mana = m.mana;
            let act = action[i];
            if alive_entry[i] && exhausted[i] == 0 {
                stam -= STAMINA_COST[act];
                mana -= MANA_COST[act];
            }
            stam = (stam + 10).min(100);
            mana = (mana + 5).min(100);

            let is_dead = if hp_after[i] == 0 { 1u32 } else { 0u32 };
            if is_dead == 0 {
                all_dead = 0;
            }

            outputs[out_at] = act as u32;
            outputs[out_at + 1] = exhausted[i];
            outputs[out_at + 2] = hit_arr[i];
            outputs[out_at + 3] = crit_arr[i];
            outputs[out_at + 4] = dmg_dealt[i];
            outputs[out_at + 5] = heal_done[i];
            outputs[out_at + 6] = dmg_taken[i];
            outputs[out_at + 7] = dmg_absorbed[i];
            outputs[out_at + 8] = hp_after[i] as u32;
            outputs[out_at + 9] = stam as u32;
            outputs[out_at + 10] = mana as u32;
            outputs[out_at + 11] = g.round + 1;
            outputs[out_at + 12] = is_dead;
            outputs[out_at + 13] = threat_half[i];
            outputs[out_at + 14] = timer[i];
            outputs[out_at + 15] = targeted[i];
            outputs[out_at + 16] = eff_count[i];
            outputs[out_at + 17] = eff_def[i] as u32;
            out_at += MEMBER_OUT_LEN;
        }

        outputs[header_base] = n as u32;
        outputs[header_base + 1] = boss_hp as u32;
        outputs[header_base + 2] = boss_defeated;
        outputs[header_base + 3] = all_dead;
        outputs[header_base + 4] = target_count;
        outputs[header_base + 5] = die_calls;
        outputs[header_base + 6] = hit_calls;
        outputs[header_base + 7] = player_dmg_calls;
        outputs[header_base + 8] = crit_calls;
        outputs[header_base + 9] = boss_dmg_calls;
    }
}

fn checksum(outputs: &[u32]) -> u64 {
    let mut sum = 0u64;
    for &v in outputs {
        sum += u64::from(v);
    }
    sum
}

fn dump(parsed: &ParsedInputs, outputs: &[u32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("round.rust.tsv")?);
        for (i, g) in parsed.groups.iter().enumerate() {
            write!(out, "{}", i + 1)?;
            let len = HEADER_LEN + g.n * MEMBER_OUT_LEN;
            for &val in &outputs[g.out_start..g.out_start + len] {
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
    let mut outputs = vec![u32::MAX; parsed.total_out];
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
