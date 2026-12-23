use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 2048;
const FIELDS: usize = 14;
const STRIDE: usize = 4 + 100 * FIELDS;
type Input = [u16; 822];
type Output = [i32; STRIDE];

fn load() -> io::Result<Vec<Input>> {
    let data = fs::read("battle.in")?;
    let mut at = 0;
    let mut number = |delimiter: u8, max: u16| {
        let start = at;
        let mut value = 0u16;
        while at < data.len() && data[at].is_ascii_digit() {
            // The largest allowed prefix is ROWS, so the next step fits u16.
            value = value * 10 + u16::from(data[at] - b'0');
            assert!(value <= max, "Field out of bounds");
            at += 1;
        }
        assert!(at > start && data.get(at) == Some(&delimiter), "Malformed TSV");
        at += 1;
        value
    };
    let limits = [100, 100, 100, 30, 100, 100, 60, 60, 14, 14];
    let mut rows = vec![[0; 822]; ROWS];
    for (i, row) in rows.iter_mut().enumerate() {
        assert_eq!(number(b'\t', ROWS as u16) as usize, i + 1, "Invalid ID");
        for (j, field) in row.iter_mut().enumerate() {
            let limit = if j < 20 { limits[j % 10] } else { 999 };
            *field = number(if j == 821 { b'\n' } else { b'\t' }, limit);
        }
        for p in [0, 10] {
            assert!(row[p] > 0 && row[p + 6] > 0 && row[p + 6] <= row[p + 7]);
        }
    }
    assert_eq!(at, data.len(), "Trailing data");
    Ok(rows)
}

const STAMINA: [i32; 12] = [0, 20, 0, 35, 0, 0, 35, 0, 25, 0, 15, 35];
const MANA: [i32; 12] = [0, 0, 15, 0, 30, 20, 0, 35, 10, 30, 10, 0];
const FACTOR: [f64; 12] = [0., 1., 1.2, 0., 0., 0., 2., 1., 0.9, 0., 0., 1.8];

#[derive(Clone, Copy, Default)]
struct Effect {
    action: usize,
    remaining: u8,
    amount: i32,
}

#[derive(Default)]
struct Fighter {
    hp: i32,
    stamina: i32,
    mana: i32,
    defence: i32,
    effects: [Effect; 3],
}

impl Fighter {
    fn new(stats: &[u16]) -> Self {
        Self {
            hp: stats[0].into(),
            stamina: stats[1].into(),
            mana: stats[2].into(),
            ..Self::default()
        }
    }

    fn choose(&mut self, stats: &[u16], round: usize) -> usize {
        if round > 0 {
            self.stamina = (self.stamina + 10).min(100);
            self.mana = (self.mana + 5).min(100);
        }
        self.defence = i32::from(stats[4]);
        if self.effects.iter().any(|e| e.action == 10) {
            self.defence += 30;
        }
        let k = stats[8 + round % 2] as usize;
        if k < 12 && self.stamina >= STAMINA[k] && self.mana >= MANA[k] {
            k
        } else {
            0
        }
    }

    fn apply(&mut self, action: usize, remaining: u8, amount: i32) {
        // Active entries are packed in insertion order. Refresh in the same slot.
        let slot = self.effects.iter_mut()
            .find(|e| e.action == action || e.action == 0).unwrap();
        *slot = Effect { action, remaining, amount };
    }

    fn heal(&mut self, amount: i32) -> i32 {
        let gain = amount.min(100 - self.hp);
        self.hp += gain;
        gain
    }

    fn tick(&mut self, log: &mut [i32], side: usize) {
        let mut kept = 0;
        for mut e in self.effects {
            if e.action == 0 {
                break;
            }
            match e.action {
                8 => {
                    self.hp -= e.amount;
                    log[4 + (1 - side)] += e.amount;
                }
                9 => log[6 + side] += self.heal(e.amount),
                _ => {}
            }
            e.remaining -= 1;
            if e.remaining > 0 {
                self.effects[kept] = e;
                kept += 1;
            }
        }
        self.effects[kept..].fill(Effect::default());
    }
}

fn mitigate(raw: f64, defence: i32) -> i32 {
    let d = f64::from(defence);
    ((raw * (1.0 - d / (d + 100.0))).floor() as i32).max(1)
}

fn battle(row: &Input, out: &mut Output) {
    let stats = [&row[..10], &row[10..20]];
    let mut fighters = [Fighter::new(stats[0]), Fighter::new(stats[1])];
    let mut cursor = 20;
    let mut draw = || {
        let value = f64::from(row[cursor]) / 1000.0;
        cursor += 1;
        value
    };
    let a = f64::from(stats[0][3]) + (draw() * 20.0).floor();
    let b = f64::from(stats[1][3]) + (draw() * 20.0).floor();
    let first = usize::from(b > a);
    let mut total = 0;
    let mut rounds = 0;
    for log in out[4..].chunks_exact_mut(FIELDS) {
        let actions = [
            fighters[0].choose(stats[0], rounds),
            fighters[1].choose(stats[1], rounds),
        ];
        rounds += 1;
        log[0] = actions[0] as i32;
        log[1] = actions[1] as i32;
        log[2..8].fill(0);
        for side in [first, 1 - first] {
            let target = 1 - side;
            let k = actions[side];
            let stance = actions[target];
            fighters[side].stamina -= STAMINA[k];
            fighters[side].mana -= MANA[k];
            if fighters[side].hp <= 0 {
                break;
            }
            log[2 + side] = 1;
            match k {
                5 => log[6 + side] += fighters[side].heal(20),
                9 => fighters[side].apply(9, 4, 8),
                10 => fighters[side].apply(10, 3, 0),
                _ => {}
            }
            let magic = matches!(k, 2 | 7);
            let block = if magic { 4 } else { 3 };
            if FACTOR[k] == 0.0 || stance == block {
                continue;
            }
            let die = (draw() * 20.0).floor() as i32 + 1;
            if die == 1 || (die != 20 && draw() >= 0.5) {
                continue;
            }
            let low = stats[side][6];
            let range = stats[side][7] - low + 1;
            let raw = f64::from(low) + (draw() * f64::from(range)).floor();
            let channel = if matches!(stance, 5 | 6) { 1.5 } else { 1.0 };
            let mut scaled = (raw * FACTOR[k] * channel).floor();
            if draw() < 0.05 {
                scaled = (scaled * 1.5).floor();
            }
            let magic_def = i32::from(stats[target][5]);
            let defence = match k {
                2 | 7 => magic_def,
                11 => fighters[target].defence / 2,
                _ => fighters[target].defence,
            };
            let mut damage = mitigate(scaled, defence);
            if stance == 0 {
                damage = ((f64::from(damage) * (1.0 - 0.35)).floor() as i32).max(1);
            }
            fighters[target].hp -= damage;
            log[4 + side] = damage;
            if k == 7 {
                log[6 + side] += fighters[side].heal(damage / 4);
            } else if k == 8 {
                let poison = mitigate(f64::from(5 + damage / 5), magic_def);
                fighters[target].apply(8, 3, poison);
            }
        }
        if fighters[0].hp > 0 && fighters[1].hp > 0 {
            for (side, f) in fighters.iter_mut().enumerate() {
                f.tick(log, side);
            }
        }
        total += log[4];
        for (side, f) in fighters.iter().enumerate() {
            log[8 + side] = f.hp.max(0);
            log[10 + side] = f.stamina;
            log[12 + side] = f.mana;
        }
        if fighters[0].hp <= 0 || fighters[1].hp <= 0 {
            break;
        }
    }
    out[0] = match (fighters[0].hp > 0, fighters[1].hp > 0) {
        (true, false) => 1,
        (false, true) => 2,
        _ => 3,
    };
    out[1] = rounds as i32;
    out[2] = (cursor - 20) as i32;
    out[3] = total;
}

fn record(row: &Output) -> &[i32] {
    &row[..4 + row[1] as usize * FIELDS]
}

fn dump(outputs: &[Output]) -> io::Result<()> {
    let mut file = BufWriter::new(File::create("battle.rust.tsv")?);
    for (i, row) in outputs.iter().enumerate() {
        write!(file, "{}", i + 1)?;
        for field in record(row) {
            write!(file, "\t{field}")?;
        }
        writeln!(file)?;
    }
    file.flush()
}

fn main() -> io::Result<()> {
    println!("START");
    io::stdout().flush()?;
    let start = Instant::now();
    let inputs = load()?;
    let parse_ns = start.elapsed().as_nanos();
    let mut outputs = vec![[-1; STRIDE]; ROWS];
    println!("READY {parse_ns}");
    io::stdout().flush()?;
    for command in io::stdin().lines() {
        match command?.as_str() {
            "RUN" => {
                let before = Instant::now();
                for (row, out) in inputs.iter().zip(&mut outputs) {
                    battle(row, out);
                }
                let elapsed = before.elapsed().as_nanos();
                let sum: i64 = outputs.iter().flat_map(record).map(|&n| i64::from(n)).sum();
                println!("RESULT {elapsed} {sum}");
            }
            "DUMP" => {
                dump(&outputs)?;
                println!("DUMPED");
            }
            "QUIT" => break,
            _ => panic!("Unexpected command"),
        }
        io::stdout().flush()?;
    }
    Ok(())
}
