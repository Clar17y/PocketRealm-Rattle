//! Clients that ask again as soon as they have the answer. Plain Rust: `rustc -O load.rs`.
//!
//!     load PORT TOKENS CLIENTS SECONDS read|write|live
//!
//! TOKENS has one line for each player. Every client is another player on a connection of its own.
//! The first fifth of the time warms up and doesn't count. The result is one line of JSON.

use std::collections::BTreeMap;
use std::io::{Read, Write};
use std::net::TcpStream;
use std::sync::atomic::{AtomicU8, Ordering};
use std::sync::{Arc, Barrier};
use std::thread;
use std::time::{Duration, Instant};

fn ask(stream: &mut TcpStream, request: &[u8], bytes: &mut Vec<u8>) -> std::io::Result<u16> {
    stream.write_all(request)?;
    bytes.clear();
    let mut chunk = [0u8; 4096];
    loop {
        let n = stream.read(&mut chunk)?;
        if n == 0 { return Err(std::io::ErrorKind::UnexpectedEof.into()); }
        bytes.extend_from_slice(&chunk[..n]);
        let Some(end) = bytes.windows(4).position(|w| w == b"\r\n\r\n") else { continue };
        let head = String::from_utf8_lossy(&bytes[..end]).to_ascii_lowercase();
        let length: usize = head.split("content-length: ").nth(1).and_then(|t| t.lines().next()).and_then(|t| t.trim().parse().ok()).unwrap_or(0);
        if bytes.len() >= end + 4 + length { return Ok(head[9..12].parse().unwrap_or(0)); }
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (port, clients, seconds): (u16, usize, f64) = (args[0].parse().unwrap(), args[2].parse().unwrap(), args[3].parse().unwrap());
    let kind = args[4].clone();
    let tokens: Vec<String> = std::fs::read_to_string(&args[1]).unwrap().lines().map(|l| l.to_string()).collect();
    assert!(tokens.len() >= clients, "every client needs a player");
    // 0 warms up, 1 counts, 2 stops.
    let (phase, gate) = (Arc::new(AtomicU8::new(0)), Arc::new(Barrier::new(clients + 1)));
    let threads: Vec<_> = tokens.into_iter().take(clients).map(|token| {
        let (phase, gate, kind) = (phase.clone(), gate.clone(), kind.clone());
        thread::Builder::new().stack_size(128 * 1024).spawn(move || {
            let request = match kind.as_str() {
                "write" => format!("POST /api/v1/turns/spend HTTP/1.1\r\nhost: a\r\nauthorization: Bearer {token}\r\ncontent-type: application/json\r\ncontent-length: 12\r\n\r\n{{\"amount\":1}}"),
                "live" => "GET /health/live HTTP/1.1\r\nhost: a\r\n\r\n".to_string(),
                _ => format!("GET /api/v1/turns HTTP/1.1\r\nhost: a\r\nauthorization: Bearer {token}\r\n\r\n"),
            };
            let mut stream = TcpStream::connect(("127.0.0.1", port)).unwrap();
            stream.set_nodelay(true).unwrap();
            stream.set_read_timeout(Some(Duration::from_secs(60))).unwrap();
            let (mut times, mut statuses, mut bytes) = (Vec::with_capacity(4096), BTreeMap::new(), Vec::new());
            gate.wait();
            loop {
                let before = phase.load(Ordering::Relaxed);
                if before == 2 { break; }
                let start = Instant::now();
                let status = ask(&mut stream, request.as_bytes(), &mut bytes).unwrap_or(0);
                let took = start.elapsed();
                // Only what begins and ends in the counted time.
                if before == 1 && phase.load(Ordering::Relaxed) == 1 {
                    times.push(took.as_micros() as u32);
                    *statuses.entry(status).or_insert(0u64) += 1;
                }
                if status == 0 { break; }
            }
            (times, statuses)
        }).unwrap()
    }).collect();
    gate.wait();
    thread::sleep(Duration::from_secs_f64(seconds / 5.0));
    phase.store(1, Ordering::SeqCst);
    let start = Instant::now();
    thread::sleep(Duration::from_secs_f64(seconds));
    phase.store(2, Ordering::SeqCst);
    let took = start.elapsed().as_secs_f64();
    let (mut times, mut statuses) = (Vec::new(), BTreeMap::new());
    for thread in threads {
        let (own, codes) = thread.join().unwrap();
        times.extend(own);
        for (code, n) in codes { *statuses.entry(code).or_insert(0u64) += n; }
    }
    times.sort_unstable();
    let at = |q: f64| if times.is_empty() { 0.0 } else { times[((q * times.len() as f64).ceil() as usize).clamp(1, times.len()) - 1] as f64 / 1000.0 };
    let codes: Vec<String> = statuses.iter().map(|(code, n)| format!("\"{code}\":{n}")).collect();
    println!("{{\"kind\":\"{kind}\",\"clients\":{clients},\"seconds\":{took:.2},\"requests\":{},\"perSecond\":{:.0},\"p50\":{:.2},\"p95\":{:.2},\"p99\":{:.2},\"max\":{:.2},\"statuses\":{{{}}}}}",
        times.len(), times.len() as f64 / took, at(0.5), at(0.95), at(0.99), at(1.0), codes.join(","));
}
