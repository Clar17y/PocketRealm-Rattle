//! Safe Rust benchmark worker for four-entry threat actions and stable target selection.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 100_000;
const TAUNT_BONUS: u64 = 1u64 << 34;

#[derive(Clone, Copy, Default)]
struct InputRow {
    actor: u32,
    action: u32,
    amount: u32,
    ids: [u32; 4],
    halves: [u32; 4],
    timers: [u32; 4],
    masks: [u32; 4],
}

#[derive(Clone, Copy)]
struct OutputRow {
    before: u32,
    after: u32,
    ticked: u32,
    u_halves: [u64; 4],
    u_timers: [u32; 4],
    t_halves: [u64; 4],
    t_timers: [u32; 4],
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            before: u32::MAX,
            after: u32::MAX,
            ticked: u32::MAX,
            u_halves: [u64::MAX; 4],
            u_timers: [u32::MAX; 4],
            t_halves: [u64::MAX; 4],
            t_timers: [u32::MAX; 4],
        }
    }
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

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("party.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u32(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u32, "Invalid row ID");

        row.actor = parse_u32(&data, &mut at, b'\t');
        assert!(row.actor > 0, "Invalid actor ID");

        row.action = parse_u32(&data, &mut at, b'\t');
        assert!(row.action <= 3, "Invalid action: {}", row.action);

        row.amount = parse_u32(&data, &mut at, b'\t');

        let n = parse_u32(&data, &mut at, b'\t');
        assert!(n == 4, "Invalid tuple count: {n}");

        for j in 0..4 {
            let pid = parse_u32(&data, &mut at, b'\t');
            assert!(pid > 0, "Invalid player ID");
            let half = parse_u32(&data, &mut at, b'\t');
            let timer = parse_u32(&data, &mut at, b'\t');
            let mask = parse_u32(&data, &mut at, if j == 3 { b'\n' } else { b'\t' });
            assert!(mask <= 7, "Invalid alive mask: {mask}");

            row.ids[j] = pid;
            row.halves[j] = half;
            row.timers[j] = timer;
            row.masks[j] = mask;
        }
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

#[inline(always)]
fn select_target(
    bit: u32,
    ids: &[u32; 4],
    halves: &[u64; 4],
    timers: &[u32; 4],
    eff_masks: &[u32; 4],
) -> u32 {
    let mut best_id = 0u32;
    let mut best_score = 0u64;
    let mut j = 0usize;
    while j < 4 {
        if (eff_masks[j] & bit) != 0 {
            let bonus = if timers[j] > 0 { TAUNT_BONUS } else { 0 };
            let score = 1u64 + halves[j] + bonus;
            if score > best_score {
                best_score = score;
                best_id = ids[j];
            }
        }
        j += 1;
    }
    best_id
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let ids = inp.ids;
        let mut halves = [
            u64::from(inp.halves[0]),
            u64::from(inp.halves[1]),
            u64::from(inp.halves[2]),
            u64::from(inp.halves[3]),
        ];
        let mut timers = inp.timers;
        let m = inp.masks;

        // Merged live masks across duplicate player IDs.
        let eff_masks = [
            m[0] | (if ids[1] == ids[0] { m[1] } else { 0 })
                | (if ids[2] == ids[0] { m[2] } else { 0 })
                | (if ids[3] == ids[0] { m[3] } else { 0 }),
            m[1] | (if ids[0] == ids[1] { m[0] } else { 0 })
                | (if ids[2] == ids[1] { m[2] } else { 0 })
                | (if ids[3] == ids[1] { m[3] } else { 0 }),
            m[2] | (if ids[0] == ids[2] { m[0] } else { 0 })
                | (if ids[1] == ids[2] { m[1] } else { 0 })
                | (if ids[3] == ids[2] { m[3] } else { 0 }),
            m[3] | (if ids[0] == ids[3] { m[0] } else { 0 })
                | (if ids[1] == ids[3] { m[1] } else { 0 })
                | (if ids[2] == ids[3] { m[2] } else { 0 }),
        ];

        let before = select_target(1, &ids, &halves, &timers, &eff_masks);

        if inp.action != 0 {
            let amt = u64::from(inp.amount);
            let mut j = 0usize;
            while j < 4 {
                if ids[j] == inp.actor {
                    match inp.action {
                        1 => halves[j] += 2 * amt,
                        2 => halves[j] += amt,
                        _ => {
                            halves[j] += 1000;
                            timers[j] = inp.amount;
                        }
                    }
                    break;
                }
                j += 1;
            }
        }

        let after = select_target(2, &ids, &halves, &timers, &eff_masks);
        let u_halves = halves;
        let u_timers = timers;

        let mut j = 0usize;
        while j < 4 {
            if timers[j] == 1 {
                timers[j] = 0;
                halves[j] = halves[j].saturating_sub(1000);
            } else if timers[j] > 1 {
                timers[j] -= 1;
            }
            j += 1;
        }

        let ticked = select_target(4, &ids, &halves, &timers, &eff_masks);

        *out = OutputRow {
            before,
            after,
            ticked,
            u_halves,
            u_timers,
            t_halves: halves,
            t_timers: timers,
        };
    }
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += u64::from(row.before)
            + u64::from(row.after)
            + u64::from(row.ticked)
            + row.u_halves[0]
            + u64::from(row.u_timers[0])
            + row.t_halves[0]
            + u64::from(row.t_timers[0])
            + row.u_halves[1]
            + u64::from(row.u_timers[1])
            + row.t_halves[1]
            + u64::from(row.t_timers[1])
            + row.u_halves[2]
            + u64::from(row.u_timers[2])
            + row.t_halves[2]
            + u64::from(row.t_timers[2])
            + row.u_halves[3]
            + u64::from(row.u_timers[3])
            + row.t_halves[3]
            + u64::from(row.t_timers[3]);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("party.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.before,
                row.after,
                row.ticked,
                row.u_halves[0],
                row.u_timers[0],
                row.t_halves[0],
                row.t_timers[0],
                row.u_halves[1],
                row.u_timers[1],
                row.t_halves[1],
                row.t_timers[1],
                row.u_halves[2],
                row.u_timers[2],
                row.t_halves[2],
                row.t_timers[2],
                row.u_halves[3],
                row.u_timers[3],
                row.t_halves[3],
                row.t_timers[3],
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
