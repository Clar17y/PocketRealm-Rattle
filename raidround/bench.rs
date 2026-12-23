//! Safe Rust benchmark worker for the bounded raid round transition.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 8192;
const MAX_PLAYERS: usize = 8;
const MAX_ENEMIES: usize = 8;
const MAX_ROLLS: usize = MAX_PLAYERS + MAX_ENEMIES;
const MAX_OUT_PER_ROW: usize = 10 + 17 * MAX_PLAYERS + 5 * MAX_ENEMIES;

const STAMINA_COST: [u32; 12] = [0, 20, 0, 0, 35, 0, 0, 0, 20, 0, 0, 0];
const MANA_COST: [u32; 12] = [0, 0, 0, 0, 0, 30, 35, 20, 0, 0, 0, 0];

#[derive(Clone, Copy, Default)]
struct PlayerIn {
    hp: u32,
    stamina: u32,
    mana: u32,
    desired: u8,
    armour: u32,
    pref_target: u8,
    manual_heal: u8,
    threat_half: u64,
    timer: u8,
    root: u8,
    burn: u32,
}

#[derive(Clone, Copy, Default)]
struct EnemyIn {
    hp: u32,
    armour: u32,
    magic: u8,
    pinned: u8,
    burn: u32,
}

#[derive(Clone, Copy, Default)]
struct RollIn {
    hit: u32,
    raw: u32,
    crit: u8,
}

#[derive(Clone, Copy)]
struct InputRow {
    turn: u32,
    n: u8,
    m: u8,
    players: [PlayerIn; MAX_PLAYERS],
    enemies: [EnemyIn; MAX_ENEMIES],
    rolls: [RollIn; MAX_ROLLS],
}

impl Default for InputRow {
    fn default() -> Self {
        Self {
            turn: 0,
            n: 0,
            m: 0,
            players: [PlayerIn::default(); MAX_PLAYERS],
            enemies: [EnemyIn::default(); MAX_ENEMIES],
            rolls: [RollIn::default(); MAX_ROLLS],
        }
    }
}

fn parse_u64(data: &[u8], at: &mut usize, delimiter: u8) -> u64 {
    assert!(*at < data.len(), "Malformed TSV");
    let first = data[*at];
    assert!(first.is_ascii_digit(), "Malformed TSV");
    let mut n = u64::from(first - b'0');
    *at += 1;
    if first == b'0' {
        if *at < data.len() && data[*at].is_ascii_digit() {
            panic!("Leading zero in TSV");
        }
    } else {
        while *at < data.len() && data[*at].is_ascii_digit() {
            n = n
                .checked_mul(10)
                .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
                .expect("Integer overflow in TSV");
            *at += 1;
        }
    }
    assert!(
        *at < data.len() && data[*at] == delimiter,
        "Malformed TSV"
    );
    *at += 1;
    n
}

fn parse_bounded_u32(data: &[u8], at: &mut usize, delimiter: u8, min: u32, max: u32) -> u32 {
    let val = parse_u64(data, at, delimiter);
    assert!(
        val >= u64::from(min) && val <= u64::from(max),
        "Field out of bounds: {val}"
    );
    val as u32
}

fn parse_bounded_u64(data: &[u8], at: &mut usize, delimiter: u8, min: u64, max: u64) -> u64 {
    let val = parse_u64(data, at, delimiter);
    assert!(val >= min && val <= max, "Field out of bounds: {val}");
    val
}

fn is_valid_action(code: u32) -> bool {
    matches!(code, 0 | 1 | 4 | 5 | 6 | 7 | 8 | 11)
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("round.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.turn = parse_bounded_u32(&data, &mut at, b'\t', 1, 65535);
        let n = parse_bounded_u32(&data, &mut at, b'\t', 1, MAX_PLAYERS as u32) as usize;
        let m = parse_bounded_u32(&data, &mut at, b'\t', 1, MAX_ENEMIES as u32) as usize;
        row.n = n as u8;
        row.m = m as u8;

        for p in 0..n {
            let hp = parse_bounded_u32(&data, &mut at, b'\t', 0, 1000);
            let stamina = parse_bounded_u32(&data, &mut at, b'\t', 0, 100);
            let mana = parse_bounded_u32(&data, &mut at, b'\t', 0, 100);
            let desired = parse_bounded_u32(&data, &mut at, b'\t', 0, 11);
            assert!(is_valid_action(desired), "Invalid action: {desired}");
            let armour = parse_bounded_u32(&data, &mut at, b'\t', 0, 1024);
            let pref_target = parse_bounded_u32(&data, &mut at, b'\t', 0, (m + 1) as u32) as u8;
            let manual_heal = parse_bounded_u32(&data, &mut at, b'\t', 0, (n + 1) as u32) as u8;
            let threat_half = parse_bounded_u64(&data, &mut at, b'\t', 0, 1_000_000_000);
            let timer = parse_bounded_u32(&data, &mut at, b'\t', 0, 3) as u8;
            let root = parse_bounded_u32(&data, &mut at, b'\t', 0, 1) as u8;
            let burn = parse_bounded_u32(&data, &mut at, b'\t', 0, 1024);

            row.players[p] = PlayerIn {
                hp,
                stamina,
                mana,
                desired: desired as u8,
                armour,
                pref_target,
                manual_heal,
                threat_half,
                timer,
                root,
                burn,
            };
        }

        for e in 0..m {
            let hp = parse_bounded_u32(&data, &mut at, b'\t', 0, 1000);
            let armour = parse_bounded_u32(&data, &mut at, b'\t', 0, 1024);
            let magic = parse_bounded_u32(&data, &mut at, b'\t', 0, 1) as u8;
            let pinned = parse_bounded_u32(&data, &mut at, b'\t', 0, 1) as u8;
            let burn = parse_bounded_u32(&data, &mut at, b'\t', 0, 1024);

            row.enemies[e] = EnemyIn {
                hp,
                armour,
                magic,
                pinned,
                burn,
            };
        }

        let total_rolls = n + m;
        for r in 0..total_rolls {
            let hit = parse_bounded_u32(&data, &mut at, b'\t', 0, 999);
            let raw = parse_bounded_u32(&data, &mut at, b'\t', 1, 1024);
            let delim = if r + 1 == total_rolls { b'\n' } else { b'\t' };
            let crit = parse_bounded_u32(&data, &mut at, delim, 0, 1) as u8;
            row.rolls[r] = RollIn { hit, raw, crit };
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline(always)]
fn mitigate(scaled: u32, def: u32) -> u32 {
    let def_f = f64::from(def);
    let reduction = def_f / (def_f + 100.0);
    let factor = 1.0 - reduction;
    let mitigated = (f64::from(scaled) * factor).floor() as i64;
    if mitigated < 1 {
        1
    } else {
        mitigated as u32
    }
}

fn run(inputs: &[InputRow], outputs: &mut [u64]) {
    let mut p_hp = [0u32; MAX_PLAYERS];
    let mut p_stamina = [0u32; MAX_PLAYERS];
    let mut p_mana = [0u32; MAX_PLAYERS];
    let mut p_resolved = [0u8; MAX_PLAYERS];
    let mut p_exhausted = [0u8; MAX_PLAYERS];
    let mut p_threat = [0u64; MAX_PLAYERS];
    let mut p_timer = [0u8; MAX_PLAYERS];
    let mut p_target_mob = [0u8; MAX_PLAYERS];
    let mut p_hit = [0u8; MAX_PLAYERS];
    let mut p_crit = [0u8; MAX_PLAYERS];
    let mut p_dmg_dealt = [0u64; MAX_PLAYERS];
    let mut p_heal_done = [0u32; MAX_PLAYERS];
    let mut p_heal_target = [0u8; MAX_PLAYERS];
    let mut p_dmg_taken = [0u64; MAX_PLAYERS];
    let mut p_burn_taken = [0u32; MAX_PLAYERS];

    let mut e_hp = [0u32; MAX_ENEMIES];
    let mut e_resp = [0u8; MAX_ENEMIES];
    let mut e_target_player = [0u8; MAX_ENEMIES];
    let mut e_dmg_dealt = [0u64; MAX_ENEMIES];
    let mut e_burn_taken = [0u32; MAX_ENEMIES];

    for (i, row) in inputs.iter().enumerate() {
        let n = usize::from(row.n);
        let m = usize::from(row.m);
        let next_turn = u64::from(row.turn) + 1;

        // Phase 1: Action resolution & taunts.
        for p in 0..n {
            let pin = &row.players[p];
            p_hp[p] = pin.hp;
            p_stamina[p] = pin.stamina;
            p_mana[p] = pin.mana;
            let mut threat = pin.threat_half;
            let mut timer = pin.timer;

            let (resolved, exhausted) = if pin.hp == 0 || pin.root != 0 {
                (0u8, 0u8)
            } else {
                let d = usize::from(pin.desired);
                if pin.desired == 11
                    || pin.stamina < STAMINA_COST[d]
                    || pin.mana < MANA_COST[d]
                {
                    (0u8, 1u8)
                } else {
                    (pin.desired, 0u8)
                }
            };

            if resolved == 8 {
                threat += 1000;
                timer = 2;
            }

            p_resolved[p] = resolved;
            p_exhausted[p] = exhausted;
            p_threat[p] = threat;
            p_timer[p] = timer;

            p_target_mob[p] = 0;
            p_hit[p] = 0;
            p_crit[p] = 0;
            p_dmg_dealt[p] = 0;
            p_heal_done[p] = 0;
            p_heal_target[p] = 0;
            p_dmg_taken[p] = 0;
            p_burn_taken[p] = 0;
        }

        for e in 0..m {
            e_hp[e] = row.enemies[e].hp;
            e_resp[e] = 0;
            e_target_player[e] = 0;
            e_dmg_dealt[e] = 0;
            e_burn_taken[e] = 0;
        }

        let mut used = 0usize;
        let mut raw_count = 0u64;
        let mut crit_count = 0u64;

        // Phase 2: Player attacks.
        for p in 0..n {
            if p_resolved[p] != 1 {
                continue;
            }
            let pref = usize::from(row.players[p].pref_target);
            let target = if pref >= 1 && pref <= m && e_hp[pref - 1] > 0 {
                Some(pref - 1)
            } else {
                let mut best_hp = u32::MAX;
                let mut best_idx = None;
                for e in 0..m {
                    let hp = e_hp[e];
                    if hp > 0 && hp < best_hp {
                        best_hp = hp;
                        best_idx = Some(e);
                    }
                }
                best_idx
            };

            let Some(t) = target else {
                continue;
            };
            p_target_mob[p] = (t + 1) as u8;
            let roll = row.rolls[used];
            used += 1;

            if roll.hit < 500 {
                raw_count += 1;
                crit_count += 1;
                p_hit[p] = 1;
                p_crit[p] = roll.crit;
                let scaled = if roll.crit != 0 {
                    (f64::from(roll.raw) * 1.5).floor() as u32
                } else {
                    roll.raw
                };
                let dmg = mitigate(scaled, row.enemies[t].armour);
                e_hp[t] = e_hp[t].saturating_sub(dmg);
                p_dmg_dealt[p] = u64::from(dmg);
                p_threat[p] += u64::from(dmg) * 2;
            }
        }

        // Phase 3: Healing.
        for p in 0..n {
            let act = p_resolved[p];
            if act != 6 && act != 7 {
                continue;
            }
            let (recip, amount) = if act == 6 {
                let manual = usize::from(row.players[p].manual_heal);
                let target = if manual >= 1 && manual <= n && row.players[manual - 1].hp > 0 {
                    manual - 1
                } else {
                    let mut best_hp = u32::MAX;
                    let mut best_idx = None;
                    for q in 0..n {
                        if q != p && p_hp[q] > 0 && p_hp[q] < best_hp {
                            best_hp = p_hp[q];
                            best_idx = Some(q);
                        }
                    }
                    best_idx.unwrap_or(p)
                };
                (target, 300u32)
            } else {
                (p, 200u32)
            };

            let missing = 1000 - p_hp[recip];
            let gain = amount.min(missing);
            p_hp[recip] += gain;
            p_heal_done[p] = gain;
            p_threat[p] += u64::from(gain);
            if gain > 0 {
                p_heal_target[p] = (recip + 1) as u8;
            }
        }

        // Phase 4: Enemy attacks.
        for e in 0..m {
            if e_hp[e] == 0 {
                e_resp[e] = 0;
                continue;
            }
            if row.enemies[e].pinned != 0 {
                e_resp[e] = 1;
                continue;
            }

            let mut target: Option<usize> = None;
            let mut best_taunt = false;
            let mut best_threat = 0u64;
            for p in 0..n {
                if p_hp[p] == 0 {
                    continue;
                }
                let has_taunt = p_timer[p] > 0;
                let thr = p_threat[p];
                if target.is_none()
                    || (has_taunt && !best_taunt)
                    || (has_taunt == best_taunt && thr > best_threat)
                {
                    target = Some(p);
                    best_taunt = has_taunt;
                    best_threat = thr;
                }
            }

            let Some(t) = target else {
                e_resp[e] = 2;
                continue;
            };

            e_target_player[e] = (t + 1) as u8;
            let is_magic = row.enemies[e].magic != 0;
            let t_act = p_resolved[t];
            if (!is_magic && t_act == 4) || (is_magic && t_act == 5) {
                e_resp[e] = 3;
                continue;
            }

            let roll = row.rolls[used];
            used += 1;
            if roll.hit >= 500 {
                e_resp[e] = 4;
                continue;
            }

            raw_count += 1;
            e_resp[e] = 5;

            let def = if is_magic { 0 } else { row.players[t].armour };
            let mitigated = mitigate(roll.raw, def);
            let dmg = if t_act == 6 || t_act == 7 {
                (f64::from(mitigated) * 1.5).floor() as u32
            } else if t_act == 0 {
                let reduced = (f64::from(mitigated) * 0.65).floor() as u32;
                reduced.max(1)
            } else {
                mitigated
            };

            e_dmg_dealt[e] = u64::from(dmg);
            p_dmg_taken[t] += u64::from(dmg);
            p_hp[t] = p_hp[t].saturating_sub(dmg);
        }

        // Phase 5: Costs, regen, turn, burns, taunt expiry, outcome.
        let mut players_alive = 0u64;
        for p in 0..n {
            let act = usize::from(p_resolved[p]);
            p_stamina[p] = (p_stamina[p] - STAMINA_COST[act] + 10).min(100);
            p_mana[p] = (p_mana[p] - MANA_COST[act] + 5).min(100);

            let burn = row.players[p].burn;
            if p_hp[p] > 0 && burn > 0 {
                p_burn_taken[p] = burn;
                p_dmg_taken[p] += u64::from(burn);
                p_hp[p] = p_hp[p].saturating_sub(burn);
            }

            if p_timer[p] > 0 {
                if p_timer[p] == 1 {
                    p_threat[p] = p_threat[p].saturating_sub(1000);
                }
                p_timer[p] -= 1;
            }

            if p_hp[p] > 0 {
                players_alive += 1;
            }
        }

        let mut mobs_alive = 0u64;
        let mut mobs_killed = 0u64;
        for e in 0..m {
            let burn = row.enemies[e].burn;
            if e_hp[e] > 0 && burn > 0 {
                e_burn_taken[e] = burn;
                e_hp[e] = e_hp[e].saturating_sub(burn);
            }
            if e_hp[e] > 0 {
                mobs_alive += 1;
            } else if row.enemies[e].hp > 0 {
                mobs_killed += 1;
            }
        }

        let mut out_at = i * MAX_OUT_PER_ROW;
        outputs[out_at] = n as u64;
        outputs[out_at + 1] = m as u64;
        outputs[out_at + 2] = players_alive;
        outputs[out_at + 3] = mobs_alive;
        outputs[out_at + 4] = mobs_killed;
        outputs[out_at + 5] = u64::from(mobs_alive == 0);
        outputs[out_at + 6] = u64::from(players_alive == 0);
        outputs[out_at + 7] = used as u64;
        outputs[out_at + 8] = raw_count;
        outputs[out_at + 9] = crit_count;
        out_at += 10;

        for p in 0..n {
            outputs[out_at] = u64::from(p_resolved[p]);
            outputs[out_at + 1] = u64::from(p_exhausted[p]);
            outputs[out_at + 2] = u64::from(p_target_mob[p]);
            outputs[out_at + 3] = u64::from(p_hit[p]);
            outputs[out_at + 4] = u64::from(p_crit[p]);
            outputs[out_at + 5] = p_dmg_dealt[p];
            outputs[out_at + 6] = u64::from(p_heal_done[p]);
            outputs[out_at + 7] = u64::from(p_heal_target[p]);
            outputs[out_at + 8] = p_dmg_taken[p];
            outputs[out_at + 9] = u64::from(p_burn_taken[p]);
            outputs[out_at + 10] = u64::from(p_hp[p]);
            outputs[out_at + 11] = u64::from(p_stamina[p]);
            outputs[out_at + 12] = u64::from(p_mana[p]);
            outputs[out_at + 13] = next_turn;
            outputs[out_at + 14] = u64::from(p_hp[p] == 0);
            outputs[out_at + 15] = p_threat[p];
            outputs[out_at + 16] = u64::from(p_timer[p]);
            out_at += 17;
        }

        for e in 0..m {
            outputs[out_at] = u64::from(e_resp[e]);
            outputs[out_at + 1] = u64::from(e_target_player[e]);
            outputs[out_at + 2] = e_dmg_dealt[e];
            outputs[out_at + 3] = u64::from(e_burn_taken[e]);
            outputs[out_at + 4] = u64::from(e_hp[e]);
            out_at += 5;
        }
    }
}

fn checksum(inputs: &[InputRow], outputs: &[u64]) -> u64 {
    let mut sum = 0u64;
    for (i, row) in inputs.iter().enumerate() {
        let base = i * MAX_OUT_PER_ROW;
        let len = 10 + 17 * usize::from(row.n) + 5 * usize::from(row.m);
        for k in 0..len {
            sum += outputs[base + k];
        }
    }
    sum
}

fn dump(inputs: &[InputRow], outputs: &[u64]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("round.rust.tsv")?);
        for (i, row) in inputs.iter().enumerate() {
            let base = i * MAX_OUT_PER_ROW;
            let len = 10 + 17 * usize::from(row.n) + 5 * usize::from(row.m);
            write!(out, "{}", i + 1)?;
            for k in 0..len {
                write!(out, "\t{}", outputs[base + k])?;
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
    let mut outputs = vec![u64::MAX; ROWS * MAX_OUT_PER_ROW];
    println!("READY {}", parse_ns);
    io::stdout().flush()?;

    for command in io::stdin().lines() {
        let command = command?;
        match command.as_str() {
            "RUN" => {
                let begin = Instant::now();
                run(&inputs, &mut outputs);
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
