use std::fs::File;
use std::io::{self, BufRead, BufReader, BufWriter, Write};
use std::time::Instant;

struct Request {
    amount: u32,
    rollback: u32,
    stacks: Vec<u32>,
}

#[derive(Clone, Copy, Default)]
struct Plan {
    status: u32,
    deleted: usize,
    partial_left: u32,
    missing: u32,
    committed_deletes: usize,
    consumed: u32,
}

fn parse(id: usize, line: &str) -> Request {
    let mut fields = line.split('\t');
    let row_id = fields
        .next()
        .expect("missing id")
        .parse::<usize>()
        .expect("invalid id");
    assert_eq!(row_id, id, "unexpected row id");
    let amount = fields
        .next()
        .expect("missing amount")
        .parse::<u32>()
        .expect("invalid amount");
    let rollback = fields
        .next()
        .expect("missing rollback")
        .parse::<u32>()
        .expect("invalid rollback");
    assert!(rollback <= 1, "invalid rollback flag");
    let count = fields
        .next()
        .expect("missing count")
        .parse::<usize>()
        .expect("invalid count");

    // Push parsed fields without pre-allocating from untrusted `count`.
    let mut stacks = Vec::new();
    for field in fields {
        stacks.push(field.parse::<u32>().expect("invalid stack quantity"));
    }
    assert_eq!(stacks.len(), count, "stack count mismatch");

    Request {
        amount,
        rollback,
        stacks,
    }
}

#[inline]
fn plan(stacks: &[u32], request: u32, rollback: u32) -> Plan {
    if request == 0 {
        return Plan { status: 1, ..Plan::default() };
    }

    let mut remaining: u32 = request;
    let mut deleted: usize = 0;
    let mut partial_left: u32 = 0;

    for &x in stacks {
        if remaining < x {
            partial_left = x - remaining;
            remaining = 0;
            break;
        }
        remaining -= x;
        deleted += 1;
        if remaining == 0 {
            break;
        }
    }

    let missing = remaining;
    let status = if missing > 0 { 2 } else { 0 };
    let provisional_consumed = request - missing;
    let (committed_deletes, consumed) = if rollback > 0 && missing > 0 {
        (0, 0)
    } else {
        (deleted, provisional_consumed)
    };

    Plan {
        status,
        deleted,
        partial_left,
        missing,
        committed_deletes,
        consumed,
    }
}

fn batch(rows: &[Request], results: &mut [Plan]) {
    for (r, target) in rows.iter().zip(results.iter_mut()) {
        *target = plan(&r.stacks, r.amount, r.rollback);
    }
}

fn checksum(output: &[Plan]) -> u64 {
    let mut sum = 0u64;
    for p in output {
        sum = sum
            .wrapping_add(p.status as u64)
            .wrapping_add(p.deleted as u64)
            .wrapping_add(p.partial_left as u64)
            .wrapping_add(p.missing as u64)
            .wrapping_add(p.committed_deletes as u64)
            .wrapping_add(p.consumed as u64);
    }
    sum
}

fn main() -> io::Result<()> {
    println!("START");
    io::stdout().flush()?;

    let start = Instant::now();
    let mut rows = Vec::new();
    for (i, line) in BufReader::new(File::open("fifo.in")?).lines().enumerate() {
        rows.push(parse(i + 1, &line?));
    }
    let parse_ns = start.elapsed().as_nanos();
    let mut output = vec![Plan { status: 1, ..Plan::default() }; rows.len()];

    println!("READY {}", parse_ns);
    io::stdout().flush()?;

    for command in io::stdin().lines() {
        match command?.as_str() {
            "RUN" => {
                let begin = Instant::now();
                batch(&rows, &mut output);
                let elapsed = begin.elapsed().as_nanos();
                println!("RESULT {} {}", elapsed, checksum(&output));
            }
            "DUMP" => {
                {
                    let mut out = BufWriter::new(File::create("fifo.rust.tsv")?);
                    for (i, p) in output.iter().enumerate() {
                        writeln!(
                            out,
                            "{}\t{}\t{}\t{}\t{}\t{}\t{}",
                            i + 1,
                            p.status,
                            p.deleted,
                            p.partial_left,
                            p.missing,
                            p.committed_deletes,
                            p.consumed
                        )?;
                    }
                    out.flush()?;
                }
                println!("DUMPED");
            }
            "QUIT" => break,
            other => panic!("Unknown command: {}", other),
        }
        io::stdout().flush()?;
    }

    Ok(())
}
