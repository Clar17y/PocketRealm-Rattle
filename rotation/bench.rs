#![forbid(unsafe_code)]
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::str::Split;
use std::time::Instant;

const ROWS: usize = 8192;
const LIMIT: u32 = 1_000_000;

struct Spell {
    round: usize,
    name: Vec<u8>,
    damage: u32,
    heal: Option<u32>,
    mode: u32,
    stat: u32,
    modifier: f64,
    duration: u32,
}

struct Input {
    id: u32,
    name: u32,
    stats: [u32; 12],
    spells: Vec<Spell>,
    capacity: usize,
}

struct Fields<'a>(Split<'a, char>);

impl Fields<'_> {
    fn word(&mut self) -> u64 {
        let text = self.0.next().expect("Missing TSV field");
        assert!(!text.starts_with('0') || text == "0", "Leading zero");
        assert!(text.bytes().all(|b| b.is_ascii_digit()), "Invalid decimal");
        text.parse().expect("Empty or overflowing integer")
    }

    fn uint(&mut self, max: u32) -> u32 {
        let n = self.word();
        assert!(n <= u64::from(max), "Field out of range");
        n as u32
    }

    fn spell(&mut self) -> Spell {
        let round = self.uint(256) as usize;
        let len = self.uint(256);
        let name = (0..len).map(|_| self.uint(127) as u8).collect();
        let damage = self.uint(LIMIT);
        let present = self.uint(1);
        let heal = self.uint(LIMIT);
        let mode = self.uint(2);
        let stat = self.uint(4);
        let modifier = f64::from_bits(self.word());
        assert!(modifier.abs() <= f64::from(LIMIT), "Invalid modifier");
        Spell {
            round,
            name,
            damage,
            heal: (present == 1).then_some(heal),
            mode,
            stat,
            modifier,
            duration: self.uint(LIMIT),
        }
    }
}

fn parse() -> io::Result<Vec<Input>> {
    let data = fs::read_to_string("build.in")?;
    let mut lines = data.split('\n');
    let mut rows = Vec::with_capacity(ROWS);
    for id in 1..=ROWS {
        let mut f = Fields(lines.next().expect("Missing row").split('\t'));
        assert_eq!(f.word(), id as u64, "Incorrect row ID");
        let id = f.uint(u32::MAX);
        let name = f.uint(u32::MAX);
        let mut stats = [0; 12];
        for (j, value) in stats.iter_mut().enumerate() {
            *value = f.uint(if matches!(j, 1 | 3 | 11) { 1 } else { LIMIT });
        }
        let base = f.uint(128);
        let extra = f.uint(128 - base);
        let capacity = f.uint(256) as usize;
        // File order already gives base spells precedence over extras.
        let spells = (0..base + extra).map(|_| f.spell()).collect();
        assert!(f.0.next().is_none(), "Extra TSV fields");
        rows.push(Input { id, name, stats, spells, capacity });
    }
    assert_eq!(lines.next(), Some(""), "Missing final newline");
    assert!(lines.next().is_none(), "Trailing input");
    Ok(rows)
}

#[derive(Clone, Copy)]
struct Definition {
    fields: [u32; 11],
    modifier: f64,
    tail: [u32; 5],
}

struct Output {
    stats: [u32; 14],
    resources: [f64; 6],
    required: usize,
    fit: bool,
    definitions: Vec<Definition>,
    slots: Vec<[u32; 4]>,
}

const UNUSED: [u32; 4] = [u32::MAX; 4];

impl Output {
    fn reserve(row: &Input) -> Self {
        let dirty = Definition {
            fields: [u32::MAX; 11],
            modifier: -1.0,
            tail: [u32::MAX; 5],
        };
        Self {
            stats: [u32::MAX; 14],
            resources: [-1.0; 6],
            required: usize::MAX,
            fit: true,
            definitions: vec![dirty; row.spells.len()],
            slots: vec![UNUSED; row.capacity],
        }
    }

    // Convert floats only for the checksum and serialized output.
    fn words(&self, fold: bool) -> impl Iterator<Item = u64> + '_ {
        let encode = move |value: f64| {
            let bits = value.to_bits();
            if fold { (bits >> 32) ^ (bits & 0xffff_ffff) } else { bits }
        };
        let used = if self.fit { self.required } else { 0 };
        assert!(self.slots[used..].iter().all(|s| *s == UNUSED));
        self.stats.into_iter().map(u64::from)
            .chain(self.resources.into_iter().map(encode))
            .chain([self.required as u64, self.fit as u64])
            .chain(self.definitions.iter().flat_map(move |d| {
                d.fields.into_iter().map(u64::from)
                    .chain([encode(d.modifier)])
                    .chain(d.tail.into_iter().map(u64::from))
            }))
            .chain(self.slots[..used].iter().flatten().copied().map(u64::from))
    }
}

struct Scratch {
    keys: [[u8; 256]; 128],
    last: [usize; 128],
}

fn convert(row: &Input, out: &mut Output, scratch: &mut Scratch) {
    let [hp, has_current, current, has_cap, cap, accuracy, defence, magic_defence,
        evasion, low, high, magic] = row.stats;
    out.stats = [
        row.id, row.name,
        if has_current == 1 { current } else { hp },
        if has_cap == 1 { cap } else { hp },
        accuracy, accuracy, defence, magic_defence, evasion, 0, low, high, 0, magic,
    ];
    out.resources = [f64::INFINITY, f64::INFINITY, 0.0, f64::INFINITY, f64::INFINITY, 0.0];

    let spells = &row.spells;
    out.required = spells.iter().map(|s| s.round).max().unwrap_or(1);
    out.fit = out.required <= row.capacity;

    // All identifiers share mob_spell_. Only the normalized suffix distinguishes them.
    for (i, spell) in spells.iter().enumerate() {
        let len = spell.name.len();
        for (dst, &byte) in scratch.keys[i].iter_mut().zip(&spell.name) {
            *dst = if byte.is_ascii_alphanumeric() { byte.to_ascii_lowercase() } else { b'_' };
        }
        let first = (0..i).find(|&j| {
            spells[j].name.len() == len && scratch.keys[j][..len] == scratch.keys[i][..len]
        }).unwrap_or(i);
        out.definitions[i].fields[0] = (first + 1) as u32;
        scratch.last[first] = i;
    }

    for d in &mut out.definitions {
        let handle = d.fields[0];
        let last = scratch.last[handle as usize - 1];
        let x = &spells[last];
        let offensive = (x.damage > 0) as u32;
        let heal = x.heal.unwrap_or(0);
        let kind = if offensive == 1 { 2 } else { (heal > 0) as u32 };
        let channel = heal > 0 || (x.mode != 0 && x.damage == 0);
        let fx = x.mode == 2;
        d.fields = [
            handle, (last + 1) as u32, kind, offensive, offensive, offensive,
            x.heal.is_some() as u32, heal, channel as u32, fx as u32,
            if fx { x.stat } else { 0 },
        ];
        d.modifier = if fx { x.modifier } else { 0.0 };
        d.tail = [
            if fx { x.duration } else { 0 },
            (d.modifier < 0.0) as u32, 1, 0, 0,
        ];
    }

    if out.fit {
        for (j, slot) in out.slots[..out.required].iter_mut().enumerate() {
            *slot = match spells.iter().position(|s| s.round == j + 1) {
                Some(i) => {
                    let fields = &out.definitions[i].fields;
                    [j as u32, (i + 1) as u32, fields[0], fields[1]]
                }
                None => [j as u32, 0, 0, 0],
            };
        }
    }
}

fn dump(outputs: &[Output]) -> io::Result<()> {
    let mut file = BufWriter::new(File::create("build.rust.tsv")?);
    for (i, row) in outputs.iter().enumerate() {
        write!(file, "{}", i + 1)?;
        for value in row.words(false) {
            write!(file, "\t{value}")?;
        }
        writeln!(file)?;
    }
    file.flush()
}

fn main() -> io::Result<()> {
    println!("START");
    io::stdout().flush()?;
    let start = Instant::now();
    let rows = parse()?;
    let parse_ns = start.elapsed().as_nanos();
    let mut outputs: Vec<_> = rows.iter().map(Output::reserve).collect();
    let mut scratch = Scratch { keys: [[255; 256]; 128], last: [usize::MAX; 128] };
    println!("READY {parse_ns}");
    io::stdout().flush()?;
    for line in io::stdin().lines() {
        match line?.as_str() {
            "RUN" => {
                let before = Instant::now();
                for (row, out) in rows.iter().zip(&mut outputs) {
                    convert(row, out, &mut scratch);
                }
                let elapsed = before.elapsed().as_nanos();
                let sum: u64 = outputs.iter().flat_map(|row| row.words(true)).sum();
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
