//! Safe Rust benchmark worker for the bounded raid-round slice.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 100_000;
const IN_STRIDE: usize = 16;
const OUT_STRIDE: usize = 15;

const BOUNDS: [(u32, u32); IN_STRIDE] = [
    (1, 4096),      // hp
    (1, 4096),      // mob_hp
    (0, 100),       // stamina
    (0, 50),        // mana
    (0, 1024),      // defence
    (0, 1024),      // mob_defence
    (0, 1_000_000), // threat
    (0, 3),         // taunt
    (1, 65535),     // turn
    (0, 1024),      // player_dot
    (0, 1024),      // mob_dot
    (0, 999),       // player_roll
    (1, 1024),      // raw
    (0, 1),         // critical
    (0, 999),       // mob_roll
    (1, 1024),      // reply
];

fn parse_u32(data: &[u8], at: &mut usize, delimiter: u8) -> u32 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n * 10 + (data[*at] - b'0') as u64;
        assert!(n <= u32::MAX as u64, "Integer overflow in TSV");
        *at += 1;
    }
    assert!(*at > start && *at < data.len() && data[*at] == delimiter, "Malformed TSV");
    *at += 1;
    n as u32
}

fn load() -> io::Result<Vec<u32>> {
    let data = fs::read("round.in")?;
    let mut inputs = vec![0u32; ROWS * IN_STRIDE];
    let mut at = 0usize;

    for i in 0..ROWS {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id as usize == i + 1, "Invalid row ID");
        let base = i * IN_STRIDE;
        for f in 0..IN_STRIDE {
            let delimiter = if f + 1 == IN_STRIDE { b'\n' } else { b'\t' };
            let value = parse_u32(&data, &mut at, delimiter);
            let (min, max) = BOUNDS[f];
            assert!(value >= min && value <= max, "Field {f} out of bounds: {value}");
            inputs[base + f] = value;
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline]
fn armour_damage(raw: u32, defence: u32, critical: u32) -> u32 {
    let scaled = if critical != 0 { raw * 3 / 2 } else { raw };
    let d = defence as f64;
    let retention = 1.0 - d / (d + 100.0);
    let mitigated = (scaled as f64 * retention) as u16;
    u32::from(mitigated.max(1))
}

fn run(inputs: &[u32], outputs: &mut [u32]) {
    for (inp, out) in inputs
        .chunks_exact(IN_STRIDE)
        .zip(outputs.chunks_exact_mut(OUT_STRIDE))
    {
        let hp = inp[0];
        let mob_hp = inp[1];
        let stamina = inp[2];
        let mana = inp[3];
        let defence = inp[4];
        let mob_defence = inp[5];
        let threat = inp[6];
        let taunt = inp[7];
        let turn = inp[8];
        let player_dot = inp[9];
        let mob_dot = inp[10];
        let player_roll = inp[11];
        let raw = inp[12];
        let critical = inp[13];
        let mob_roll = inp[14];
        let reply = inp[15];

        let mut action = 0u32;
        let mut response = 0u32;
        let mut trace = 0u32;
        let mut dealt = 0u32;
        let mut counter = 0u32;
        let mut energy = stamina;

        if stamina >= 20 {
            energy -= 20;
            action = 1;
            trace = 1;
            if player_roll < 500 {
                action = 2 + critical;
                trace = 123;
                dealt = armour_damage(raw, mob_defence, critical);
            }
        }

        let mob_after_direct = mob_hp.saturating_sub(dealt);
        if mob_after_direct > 0 {
            response = 1;
            trace = trace * 10 + 4;
            if mob_roll < 500 {
                response = 2;
                trace = trace * 10 + 5;
                counter = armour_damage(reply, defence, 0);
                if stamina < 20 {
                    counter = (counter * 65 / 100).max(1);
                }
            }
        }

        let hp_after_direct = hp.saturating_sub(counter);
        let player_tick = if hp_after_direct > 0 { player_dot } else { 0 };
        let mob_tick = if mob_after_direct > 0 { mob_dot } else { 0 };
        let taken = counter + player_tick;
        let hp_after = hp_after_direct.saturating_sub(player_tick);
        let mob_after = mob_after_direct.saturating_sub(mob_tick);
        let stamina_after = (energy + 10).min(100);
        let mana_after = (mana + 5).min(50);
        let threat_penalty = if taunt == 1 { 500 } else { 0 };
        let threat_after = (threat + dealt).saturating_sub(threat_penalty);
        let taunt_after = taunt.saturating_sub(1);
        let turn_after = turn + 1;

        out[0] = action;
        out[1] = response;
        out[2] = trace;
        out[3] = dealt;
        out[4] = counter;
        out[5] = player_tick;
        out[6] = mob_tick;
        out[7] = taken;
        out[8] = hp_after;
        out[9] = mob_after;
        out[10] = stamina_after;
        out[11] = mana_after;
        out[12] = threat_after;
        out[13] = taunt_after;
        out[14] = turn_after;
    }
}

fn checksum(outputs: &[u32]) -> u64 {
    let mut sum = 0u64;
    for &value in outputs {
        sum += value as u64;
    }
    sum
}

fn dump(outputs: &[u32]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("round.rust.tsv")?);
        for (i, row) in outputs.chunks_exact(OUT_STRIDE).enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row[0], row[1], row[2], row[3], row[4], row[5], row[6], row[7],
                row[8], row[9], row[10], row[11], row[12], row[13], row[14]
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
    let mut outputs = vec![u32::MAX; ROWS * OUT_STRIDE];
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
