//! Safe Rust benchmark worker for encounter chest and conditional grants.
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::time::Instant;

const ROWS: usize = 120_000;

const U32_BOUNDS: [(u32, u32); 8] = [
    (0, 1_000_000), // rooms
    (0, 1_000_000), // bonus
    (0, 1_000),     // elites
    (0, 1_000),     // bosses
    (0, 1),         // signature
    (0, 1),         // eligible
    (0, 1_000),     // count
    (0, 1_000),     // known
];

#[derive(Clone, Copy, Default)]
struct InputRow {
    rooms: u32,
    bonus: u32,
    elites: u32,
    bosses: u32,
    signature: u32,
    eligible: u32,
    count: u32,
    known: u32,
    material: f64,
    recipe: f64,
    advanced: f64,
    pick: f64,
}

#[derive(Clone, Copy)]
struct OutputRow {
    tier: u32,
    rolls: u32,
    factor: f64,
    base: u32,
    reported: u32,
    extra: u32,
    signatures: u32,
    recipe_chance: f64,
    advanced_chance: f64,
    passed: u32,
    unlocked: u32,
    grant: u32,
    picked: u32,
    trace: u32,
}

impl OutputRow {
    fn sentinel() -> Self {
        Self {
            tier: u32::MAX,
            rolls: u32::MAX,
            factor: f64::from_bits(u64::MAX),
            base: u32::MAX,
            reported: u32::MAX,
            extra: u32::MAX,
            signatures: u32::MAX,
            recipe_chance: f64::from_bits(u64::MAX),
            advanced_chance: f64::from_bits(u64::MAX),
            passed: u32::MAX,
            unlocked: u32::MAX,
            grant: u32::MAX,
            picked: u32::MAX,
            trace: u32::MAX,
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

fn parse_draw(data: &[u8], at: &mut usize, delimiter: u8) -> f64 {
    let bits = parse_u64(data, at, delimiter);
    let value = f64::from_bits(bits);
    assert!(
        value.is_finite() && value >= 0.0_f64 && value < 1.0_f64,
        "Draw out of [0, 1) domain: {value}"
    );
    value
}

fn load() -> io::Result<Vec<InputRow>> {
    let data = fs::read("rewards.in")?;
    let mut inputs = vec![InputRow::default(); ROWS];
    let mut at = 0usize;

    for (i, row) in inputs.iter_mut().enumerate() {
        let id = parse_u64(&data, &mut at, b'\t');
        assert!(id == (i + 1) as u64, "Invalid row ID");

        row.rooms = parse_u32_bounded(&data, &mut at, b'\t', 0);
        row.bonus = parse_u32_bounded(&data, &mut at, b'\t', 1);
        assert!(row.bonus <= row.rooms, "Bonus exceeds rooms");

        row.elites = parse_u32_bounded(&data, &mut at, b'\t', 2);
        row.bosses = parse_u32_bounded(&data, &mut at, b'\t', 3);
        row.signature = parse_u32_bounded(&data, &mut at, b'\t', 4);
        row.eligible = parse_u32_bounded(&data, &mut at, b'\t', 5);
        row.count = parse_u32_bounded(&data, &mut at, b'\t', 6);
        row.known = parse_u32_bounded(&data, &mut at, b'\t', 7);
        assert!(row.known <= row.count, "Known exceeds count");

        row.material = parse_draw(&data, &mut at, b'\t');
        row.recipe = parse_draw(&data, &mut at, b'\t');
        row.advanced = parse_draw(&data, &mut at, b'\t');
        row.pick = parse_draw(&data, &mut at, b'\n');
    }

    assert!(at == data.len(), "Unexpected trailing data");
    Ok(inputs)
}

fn run(inputs: &[InputRow], outputs: &mut [OutputRow]) {
    for (inp, out) in inputs.iter().zip(outputs.iter_mut()) {
        let (tier, min_roll, options, base_recipe, base_advanced) = match inp.rooms {
            0 | 1 => (0u32, 1u32, 2.0_f64, 0.004_f64, 0.01_f64),
            2 => (1, 2, 3.0_f64, 0.015_f64, 0.03_f64),
            3 => (2, 3, 4.0_f64, 0.04_f64, 0.08_f64),
            _ => (3, 5, 5.0_f64, 0.06_f64, 0.12_f64),
        };

        let rolls = (inp.material * options).floor() as u32 + min_roll;
        let factor = 1.0_f64
            + (if inp.rooms != 0 {
                f64::from(inp.bonus) / f64::from(inp.rooms)
            } else {
                0.0_f64
            }) * 0.5_f64;

        let rolls_f = f64::from(rolls);
        let base = (rolls_f * factor).ceil() as u32;
        let role_bonus = f64::from(inp.elites) * 0.2_f64 + f64::from(inp.bosses) * 0.5_f64;
        let reported = (rolls_f * (factor + role_bonus)).ceil() as u32;
        let extra = if inp.eligible != 0 {
            reported.saturating_sub(base)
        } else {
            0
        };
        let signatures = if inp.signature != 0 {
            1 + inp.elites + 2 * inp.bosses
        } else {
            0
        };

        let recipe_chance = base_recipe * factor;
        let advanced_chance = base_advanced * factor;
        let passed_b = inp.recipe < recipe_chance;
        let unlocked_b = passed_b && inp.known < inp.count;
        let grant = if unlocked_b {
            1
        } else if inp.advanced < advanced_chance && inp.count != 0 {
            2
        } else {
            0
        };
        let picked = if unlocked_b {
            1 + inp.known + (inp.pick * f64::from(inp.count - inp.known)).floor() as u32
        } else if grant != 0 {
            1 + (inp.pick * f64::from(inp.count)).floor() as u32
        } else {
            0
        };
        let trace = if unlocked_b {
            123
        } else if grant != 0 {
            1245
        } else {
            124
        };

        *out = OutputRow {
            tier,
            rolls,
            factor,
            base,
            reported,
            extra,
            signatures,
            recipe_chance,
            advanced_chance,
            passed: u32::from(passed_b),
            unlocked: u32::from(unlocked_b),
            grant,
            picked,
            trace,
        };
    }
}

#[inline]
fn f64_xor(val: f64) -> u64 {
    let bits = val.to_bits();
    (bits >> 32) ^ (bits & 0xffff_ffff)
}

fn checksum(outputs: &[OutputRow]) -> u64 {
    let mut sum = 0u64;
    for row in outputs {
        sum += u64::from(row.tier)
            + u64::from(row.rolls)
            + f64_xor(row.factor)
            + u64::from(row.base)
            + u64::from(row.reported)
            + u64::from(row.extra)
            + u64::from(row.signatures)
            + f64_xor(row.recipe_chance)
            + f64_xor(row.advanced_chance)
            + u64::from(row.passed)
            + u64::from(row.unlocked)
            + u64::from(row.grant)
            + u64::from(row.picked)
            + u64::from(row.trace);
    }
    sum
}

fn dump(outputs: &[OutputRow]) -> io::Result<()> {
    {
        let mut out = BufWriter::new(File::create("rewards.rust.tsv")?);
        for (i, row) in outputs.iter().enumerate() {
            writeln!(
                out,
                "{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                i + 1,
                row.tier,
                row.rolls,
                row.factor.to_bits(),
                row.base,
                row.reported,
                row.extra,
                row.signatures,
                row.recipe_chance.to_bits(),
                row.advanced_chance.to_bits(),
                row.passed,
                row.unlocked,
                row.grant,
                row.picked,
                row.trace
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
