use std::io::{self, ErrorKind, Read, Write};
use std::process;

#[allow(dead_code)]
mod kernel {
    include!("../duel/bench.rs");

    pub(super) const OUT_LEN: usize = STRIDE;

    pub(super) fn run<'a>(row: &[u16; 822], out: &'a mut [i32; STRIDE]) -> &'a [i32] {
        battle(row, out);
        record(out)
    }
}

const REQ_MAGIC: u32 = 0x314c_5544; // "DUL1"
const ANS_MAGIC: u32 = 0x3153_4e41; // "ANS1"
const MAX_COUNT: usize = 128;
const FIGHT_U16S: usize = 822;
const FIGHT_BYTES: usize = FIGHT_U16S * 2;
const REQ_HDR_BYTES: usize = 16;
const ANS_HDR_BYTES: usize = 20;
const MAX_BODY_BYTES: usize = 128 * 5620;

const LIMITS: [u16; 10] = [100, 100, 100, 30, 100, 100, 60, 60, 14, 14];

fn read_header<R: Read>(reader: &mut R, buf: &mut [u8; REQ_HDR_BYTES]) -> io::Result<bool> {
    let mut pos = 0;
    while pos < REQ_HDR_BYTES {
        match reader.read(&mut buf[pos..]) {
            Ok(0) => {
                if pos == 0 {
                    return Ok(false);
                }
                return Err(io::Error::new(
                    ErrorKind::UnexpectedEof,
                    "truncated request header",
                ));
            }
            Ok(n) => pos += n,
            Err(e) if e.kind() == ErrorKind::Interrupted => continue,
            Err(e) => return Err(e),
        }
    }
    Ok(true)
}

#[inline]
fn read_u32_le(bytes: &[u8]) -> u32 {
    u32::from_le_bytes([bytes[0], bytes[1], bytes[2], bytes[3]])
}

fn decode_and_validate_fight(src: &[u8], dst: &mut [u16; FIGHT_U16S]) -> bool {
    for (j, chunk) in src.chunks_exact(2).enumerate() {
        let val = u16::from_le_bytes([chunk[0], chunk[1]]);
        let limit = if j < 20 { LIMITS[j % 10] } else { 999 };
        if val > limit {
            return false;
        }
        dst[j] = val;
    }
    for p in [0, 10] {
        if dst[p] == 0 || dst[p + 6] == 0 || dst[p + 6] > dst[p + 7] {
            return false;
        }
    }
    true
}

fn run_worker() -> io::Result<()> {
    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut reader = stdin.lock();
    let mut writer = stdout.lock();

    let mut hdr = [0u8; REQ_HDR_BYTES];
    let mut req_buf = vec![0u8; MAX_COUNT * FIGHT_BYTES];
    let mut resp_buf = Vec::with_capacity(ANS_HDR_BYTES + MAX_BODY_BYTES);
    let mut row = [0u16; FIGHT_U16S];
    let mut out = [0i32; kernel::OUT_LEN];

    while read_header(&mut reader, &mut hdr)? {
        let magic = read_u32_le(&hdr[0..4]);
        let seq = read_u32_le(&hdr[4..8]);
        let count_u32 = read_u32_le(&hdr[8..12]);
        let mode = read_u32_le(&hdr[12..16]);

        if magic != REQ_MAGIC || seq == 0 || !(1..=MAX_COUNT as u32).contains(&count_u32) || mode > 1
        {
            return Err(io::Error::new(
                ErrorKind::InvalidData,
                "invalid request header",
            ));
        }

        let count = count_u32 as usize;
        let req_bytes = count * FIGHT_BYTES;
        reader.read_exact(&mut req_buf[..req_bytes])?;

        resp_buf.clear();
        resp_buf.extend_from_slice(&ANS_MAGIC.to_le_bytes());
        resp_buf.extend_from_slice(&seq.to_le_bytes());
        resp_buf.extend_from_slice(&count_u32.to_le_bytes());
        resp_buf.extend_from_slice(&mode.to_le_bytes());
        resp_buf.extend_from_slice(&0u32.to_le_bytes()); // body_len placeholder

        for fight_bytes in req_buf[..req_bytes].chunks_exact(FIGHT_BYTES) {
            if !decode_and_validate_fight(fight_bytes, &mut row) {
                return Err(io::Error::new(
                    ErrorKind::InvalidData,
                    "invalid fight input",
                ));
            }
            let res = kernel::run(&row, &mut out);
            if mode == 1 {
                resp_buf.extend_from_slice(&(res.len() as u32).to_le_bytes());
                for &w in res {
                    resp_buf.extend_from_slice(&(w as u32).to_le_bytes());
                }
            } else {
                resp_buf.extend_from_slice(&10u32.to_le_bytes());
                for &w in &res[..4] {
                    resp_buf.extend_from_slice(&(w as u32).to_le_bytes());
                }
                let tail_start = res.len() - 6;
                for &w in &res[tail_start..] {
                    resp_buf.extend_from_slice(&(w as u32).to_le_bytes());
                }
            }
        }

        let body_len = (resp_buf.len() - ANS_HDR_BYTES) as u32;
        resp_buf[16..20].copy_from_slice(&body_len.to_le_bytes());

        writer.write_all(&resp_buf)?;
        writer.flush()?;
    }

    Ok(())
}

fn main() {
    if run_worker().is_err() {
        process::exit(1);
    }
}
