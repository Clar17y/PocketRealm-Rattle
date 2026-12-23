//! Safe Rust benchmark worker for rolling XP windows and shared boost uses.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 12_000;
const MAX_N: u64 = 256;
const MAX_TS: u64 = 31_536_000_999;
const MAX_BAL: u64 = 1_000_000_000;
const MAX_RAW: u64 = 1_000_000;
const WINDOW_MS: i64 = 43_200_000;

#[derive(Clone, Copy)]
struct EventIn {
    which: u8,
    now: u64,
    raw: u32,
}

#[derive(Clone, Copy)]
struct RowIn {
    ca: u8,
    cb: u8,
    guild: u8,
    shop: u8,
    uses: u16,
    anchor_a: u64,
    balance_a: u32,
    anchor_b: u64,
    balance_b: u32,
    n: u16,
    event_start: usize,
}

struct Prepared {
    rows: Vec<RowIn>,
    events: Vec<EventIn>,
    total_events: usize,
}

#[derive(Clone, Copy)]
struct EventOut {
    reset: u32,
    anchor: u64,
    balance: u64,
    base: u32,
    adjusted: u32,
    char_xp: u32,
    at_cap: u32,
    spent: u32,
    remaining: u32,
    efficiency: f64,
}

impl EventOut {
    fn sentinel() -> Self {
        Self {
            reset: u32::MAX,
            anchor: u64::MAX,
            balance: u64::MAX,
            base: u32::MAX,
            adjusted: u32::MAX,
            char_xp: u32::MAX,
            at_cap: u32::MAX,
            spent: u32::MAX,
            remaining: u32::MAX,
            efficiency: f64::from_bits(u64::MAX),
        }
    }
}

#[derive(Clone, Copy)]
struct RowOut {
    windows_per_day: u32,
    cap_a: u32,
    cap_b: u32,
    n: u32,
    event_start: usize,
    anchor_a: u64,
    balance_a: u64,
    anchor_b: u64,
    balance_b: u64,
    remaining: u32,
}

impl RowOut {
    fn sentinel() -> Self {
        Self {
            windows_per_day: u32::MAX,
            cap_a: u32::MAX,
            cap_b: u32::MAX,
            n: u32::MAX,
            event_start: usize::MAX,
            anchor_a: u64::MAX,
            balance_a: u64::MAX,
            anchor_b: u64::MAX,
            balance_b: u64::MAX,
            remaining: u32::MAX,
        }
    }
}

struct Outputs {
    rows: Vec<RowOut>,
    events: Vec<EventOut>,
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

fn parse_bounded(data: &[u8], at: &mut usize, delimiter: u8, max: u64, label: &str) -> u64 {
    let val = parse_u64(data, at, delimiter);
    assert!(val <= max, "{label} out of bounds: {val}");
    val
}

fn parse_n(data: &[u8], at: &mut usize) -> u16 {
    let mut n: u64 = 0;
    let start = *at;
    while *at < data.len() && data[*at].is_ascii_digit() {
        n = n
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(data[*at] - b'0')))
            .expect("Integer overflow in TSV");
        assert!(n <= MAX_N, "n out of bounds: {n}");
        *at += 1;
    }
    assert!(*at > start && *at < data.len(), "Malformed TSV");
    let expected_delim = if n == 0 { b'\n' } else { b'\t' };
    assert!(data[*at] == expected_delim, "Malformed TSV");
    *at += 1;
    n as u16
}

fn load() -> io::Result<Prepared> {
    let data = fs::read("grants.in")?;
    let mut rows = Vec::with_capacity(ROWS);
    let mut events = Vec::with_capacity(65_536);
    let mut at = 0usize;

    for i in 0..ROWS {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        let ca = parse_bounded(&data, &mut at, b'\t', 3, "ca") as u8;
        let cb = parse_bounded(&data, &mut at, b'\t', 3, "cb") as u8;
        let guild = parse_bounded(&data, &mut at, b'\t', 100, "guild") as u8;
        let shop = parse_bounded(&data, &mut at, b'\t', 100, "shop") as u8;
        let uses = parse_bounded(&data, &mut at, b'\t', 4096, "uses") as u16;
        let anchor_a = parse_bounded(&data, &mut at, b'\t', MAX_TS, "anchorA");
        let balance_a = parse_bounded(&data, &mut at, b'\t', MAX_BAL, "balanceA") as u32;
        let anchor_b = parse_bounded(&data, &mut at, b'\t', MAX_TS, "anchorB");
        let balance_b = parse_bounded(&data, &mut at, b'\t', MAX_BAL, "balanceB") as u32;
        let n = parse_n(&data, &mut at);

        let event_start = events.len();
        let n_usize = usize::from(n);
        for j in 0..n_usize {
            let last_delim = if j + 1 == n_usize { b'\n' } else { b'\t' };
            let which = parse_bounded(&data, &mut at, b'\t', 1, "which") as u8;
            let now = parse_bounded(&data, &mut at, b'\t', MAX_TS, "now");
            let raw = parse_bounded(&data, &mut at, last_delim, MAX_RAW, "raw") as u32;
            events.push(EventIn { which, now, raw });
        }

        rows.push(RowIn {
            ca,
            cb,
            guild,
            shop,
            uses,
            anchor_a,
            balance_a,
            anchor_b,
            balance_b,
            n,
            event_start,
        });
    }

    assert!(at == data.len(), "Unexpected trailing data");
    let total_events = events.len();
    Ok(Prepared {
        rows,
        events,
        total_events,
    })
}

fn run(inputs: &Prepared, outputs: &mut Outputs) {
    for (inp, out_row) in inputs.rows.iter().zip(outputs.rows.iter_mut()) {
        let windows_per_day: u32 = 24 / 12;
        let cap_a: u32 = (if inp.ca == 0 { 14_000 } else { 20_000 }) / windows_per_day;
        let cap_b: u32 = (if inp.cb == 0 { 14_000 } else { 20_000 }) / windows_per_day;
        let guild_r = f64::from(inp.guild) / 100.0_f64;
        let shop_r = f64::from(inp.shop) / 100.0_f64;

        let mut anchor_a = inp.anchor_a;
        let mut balance_a = u64::from(inp.balance_a);
        let mut anchor_b = inp.anchor_b;
        let mut balance_b = u64::from(inp.balance_b);
        let mut remaining = u32::from(inp.uses);

        let n_usize = usize::from(inp.n);
        let ev_in = &inputs.events[inp.event_start..inp.event_start + n_usize];
        let ev_out = &mut outputs.events[inp.event_start..inp.event_start + n_usize];

        for (ev, eo) in ev_in.iter().zip(ev_out.iter_mut()) {
            let spent: u32 = if remaining > 0 { 1 } else { 0 };
            remaining -= spent;

            let (mut anchor, mut balance, cap) = if ev.which != 0 {
                (anchor_b, balance_b, u64::from(cap_b))
            } else {
                (anchor_a, balance_a, u64::from(cap_a))
            };

            let elapsed = (ev.now as i64) - (anchor as i64);
            let reset: u32 = if elapsed >= WINDOW_MS { 1 } else { 0 };
            if reset != 0 {
                anchor = ev.now;
                balance = 0;
            }

            let (efficiency, base) = if balance < cap {
                let ratio = (balance as f64) / (cap as f64);
                let decayed = 1.0_f64 - ratio * ratio;
                let eff = if decayed > 0.0_f64 { decayed } else { 0.0_f64 };
                let b = (f64::from(ev.raw) * eff).round() as u32;
                (eff, b)
            } else {
                (0.0_f64, 0)
            };

            let sum_boost = guild_r + if spent != 0 { shop_r } else { 0.0_f64 };
            let bonus = if sum_boost < 0.5_f64 {
                sum_boost
            } else {
                0.5_f64
            };
            let adjusted: u32 = if bonus > 0.0_f64 {
                (f64::from(base) * (1.0_f64 + bonus)).floor() as u32
            } else {
                base
            };
            let char_xp: u32 = (f64::from(adjusted) * 0.3_f64).floor() as u32;

            balance += u64::from(base);
            let at_cap: u32 = if balance >= cap { 1 } else { 0 };

            if ev.which != 0 {
                anchor_b = anchor;
                balance_b = balance;
            } else {
                anchor_a = anchor;
                balance_a = balance;
            }

            *eo = EventOut {
                reset,
                anchor,
                balance,
                base,
                adjusted,
                char_xp,
                at_cap,
                spent,
                remaining,
                efficiency,
            };
        }

        *out_row = RowOut {
            windows_per_day,
            cap_a,
            cap_b,
            n: u32::from(inp.n),
            event_start: inp.event_start,
            anchor_a,
            balance_a,
            anchor_b,
            balance_b,
            remaining,
        };
    }
}

fn checksum(outputs: &Outputs) -> u64 {
    let mut sum = 0u64;
    for row in &outputs.rows {
        sum += u64::from(row.windows_per_day)
            + u64::from(row.cap_a)
            + u64::from(row.cap_b)
            + u64::from(row.n)
            + row.anchor_a
            + row.balance_a
            + row.anchor_b
            + row.balance_b
            + u64::from(row.remaining);
    }
    for ev in &outputs.events {
        let bits = ev.efficiency.to_bits();
        let eff_chk = ((bits >> 32) as u32) ^ (bits as u32);
        sum += u64::from(ev.reset)
            + ev.anchor
            + ev.balance
            + u64::from(ev.base)
            + u64::from(ev.adjusted)
            + u64::from(ev.char_xp)
            + u64::from(ev.at_cap)
            + u64::from(ev.spent)
            + u64::from(ev.remaining)
            + u64::from(eff_chk);
    }
    sum
}

fn dump(outputs: &Outputs) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("grants.rust.tsv")?);
        for (i, row) in outputs.rows.iter().enumerate() {
            write!(
                out,
                "{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.windows_per_day,
                row.cap_a,
                row.cap_b,
                row.n
            )?;
            let ev_slice = &outputs.events[row.event_start..row.event_start + row.n as usize];
            for ev in ev_slice {
                write!(
                    out,
                    "\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                    ev.reset,
                    ev.anchor,
                    ev.balance,
                    ev.base,
                    ev.adjusted,
                    ev.char_xp,
                    ev.at_cap,
                    ev.spent,
                    ev.remaining,
                    ev.efficiency.to_bits()
                )?;
            }
            writeln!(
                out,
                "\t{}\t{}\t{}\t{}\t{}",
                row.anchor_a, row.balance_a, row.anchor_b, row.balance_b, row.remaining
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
    let mut outputs = Outputs {
        rows: vec![RowOut::sentinel(); ROWS],
        events: vec![EventOut::sentinel(); inputs.total_events],
    };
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
