//! Several statements with one wait. This file belongs to PocketRealm-Rattle. The package does not have it.
//!
//! `Connection::query` waits for the answer to every statement. `together` writes all of them with one `Sync` at
//! the end and then reads the answers ("Pipelining" in the protocol docs). The server runs them in order. Each one
//! sees what the ones before it have done and takes its snapshot after them, as if they came one by one. After the
//! first error it skips everything up to `Sync`.
//!
//! - While the server waits for us to take an answer it reads nothing, and we take none before we have written
//!   everything. So behind the first answer that can be long at most `FITS` bytes are on their way, and the short
//!   answers before it stay below that too: this much fits into the buffers of the two systems. A longer list goes
//!   out in parts with a `Sync` each, and no part follows an error.
//! - The record of kept statements learns what the server acknowledged, statement by statement. A text that comes
//!   twice in one list is parsed once. A list of new texts can take the record over `max_statements`, by less than
//!   their number.
//! - No statement is ever sent a second time.

use crate::error::{Error, ServerError};
use crate::exchange::{Exchange, Limits, Outcome};
use crate::message::Backend;
use crate::row::Rows;
use crate::statements::Plan;
use crate::{Connection, frontend, notify};
use std::time::Instant;

const FITS: usize = 32 * 1024;

/// More than a short answer takes, with what the server says around it. Each value and each closed name adds to that.
const SHORT: usize = 128;

/// The end of every packet of `frontend`.
const SYNC: [u8; 5] = [b'S', 0, 0, 0, 4];

/// A statement and its values.
#[derive(Clone, Copy, Debug)]
pub struct Order<'a> {
    pub sql: &'a str,
    pub values: &'a [Option<String>],
    /// Whether the answer has at most one row, of a single number. In doubt it is false.
    pub short: bool,
}

/// The answers in order. If a statement failed, `failed` belongs to the one after them, and the rest did nothing.
#[derive(Debug, Default)]
pub struct Answers {
    pub rows: Vec<Rows>,
    pub failed: Option<ServerError>,
}

struct Sent<'a> {
    sql: &'a str,
    plan: Plan,
    exchange: Exchange,
}

impl Connection {
    /// Runs the statements one after the other. An `Err` leaves open how many of them ran, unless it is a
    /// `BadRequest`: then the statement it is about and all after it were not sent.
    pub fn together(&mut self, orders: &[Order<'_>]) -> Result<Answers, Error> {
        if self.unusable {
            return Err(Error::Unusable);
        }
        for Order { sql, values, .. } in orders {
            if notify::is_listen_statement(sql) {
                return Err(Error::BadRequest("LISTEN and UNLISTEN go through listen and unlisten"));
            }
            frontend::check(sql, values.len())?;
        }
        let result = self.in_parts(orders);
        if let Err(e) = &result
            && !e.leaves_connection_usable()
        {
            self.make_unusable();
        }
        result
    }

    fn in_parts(&mut self, orders: &[Order<'_>]) -> Result<Answers, Error> {
        let deadline = Instant::now().checked_add(self.options.timeout).ok_or(Error::BadRequest("the timeout is too long"))?;
        let limits = Limits { max_rows: self.options.max_rows, max_bytes: self.options.max_result_bytes };
        let mut answers = Answers::default();
        let mut bytes: Vec<u8> = Vec::new();
        let mut sent: Vec<Sent> = Vec::new();
        // New texts of this part. The record of kept statements learns of them at its end.
        let mut parsed: Vec<(&str, String)> = Vec::new();
        // What has to fit into the buffers, and whether an answer before this can be long.
        let (mut filled, mut long) = (0, false);
        for &Order { sql, values, short } in orders {
            let mut plan = match parsed.iter().find(|(text, _)| *text == sql) {
                Some((_, name)) => Plan::Reuse { name: name.clone(), close: Vec::new() },
                None => self.statements.plan(sql, self.tx),
            };
            if let Plan::Prepare { close, .. } | Plan::Reuse { close, .. } = &mut plan {
                // It names everything that waits to be closed. The statements before it close the first ones.
                let others: usize = sent.iter().map(|one| closes(&one.plan)).sum();
                close.drain(..others.min(close.len()));
            }
            let (packet, exchange) = match &plan {
                Plan::Plain => (frontend::query(sql, values)?, Exchange::new(limits)),
                Plan::Prepare { name, close } => (frontend::prepare(close, name, sql, values)?, Exchange::named(limits, close.len())),
                Plan::Reuse { name, close } => (frontend::reuse(close, name, values)?, Exchange::kept(limits, close.len())),
            };
            let brief = SHORT + 4 * values.len() + 5 * closes(&plan);
            let takes = |long: bool| if long { packet.len() } else { brief };
            if !sent.is_empty() && filled + takes(long) > FITS {
                self.part(&mut bytes, &mut sent, &mut answers, deadline)?;
                if answers.failed.is_some() {
                    return Ok(answers);
                }
                // From here on the record can forget them, and then somebody closes them.
                parsed.clear();
                (filled, long) = (0, false);
            }
            filled += takes(long);
            long |= !short;
            if let Plan::Prepare { name, .. } = &plan {
                parsed.push((sql, name.clone()));
            }
            bytes.extend_from_slice(packet.strip_suffix(&SYNC).ok_or(Error::Protocol("a packet of ours without Sync"))?);
            sent.push(Sent { sql, plan, exchange });
        }
        if !sent.is_empty() {
            self.part(&mut bytes, &mut sent, &mut answers, deadline)?;
        }
        Ok(answers)
    }

    /// Writes one part and reads its answers, to the `ReadyForQuery` at its end.
    fn part(&mut self, bytes: &mut Vec<u8>, sent: &mut Vec<Sent<'_>>, answers: &mut Answers, deadline: Instant) -> Result<(), Error> {
        bytes.extend_from_slice(&SYNC);
        self.wire.write(bytes, deadline)?;
        bytes.clear();
        let mut rest = std::mem::take(sent).into_iter().peekable();
        while let Some(Sent { sql, plan, mut exchange }) = rest.next() {
            let result = loop {
                let message = match self.wire.decoder.next_message()? {
                    Some(message) => message,
                    None => self.wire.read_message(deadline)?,
                };
                if let Backend::Notification { pid, channel, payload } = message {
                    self.notifications.push(notify::Notification { pid, channel, payload })?;
                    continue;
                }
                let complete = matches!(message, Backend::CommandComplete(_) | Backend::EmptyQuery);
                let mut outcome = exchange.on_message(message)?;
                if complete && rest.peek().is_some() {
                    // The server says this only once, after the last answer or an error.
                    outcome = exchange.on_message(Backend::ReadyForQuery(self.tx))?;
                }
                match outcome {
                    Outcome::More => {}
                    Outcome::Fatal(e) => return Err(Error::Server(e)),
                    Outcome::Done(result, status) => {
                        self.tx = status;
                        break result;
                    }
                }
            };
            self.statements.settle(&plan, sql, exchange.closed(), exchange.parsed(), exchange.failed());
            match result {
                Ok(rows) => answers.rows.push(rows),
                Err(e) => {
                    answers.failed = Some(e);
                    break;
                }
            }
        }
        Ok(())
    }
}

fn closes(plan: &Plan) -> usize {
    match plan {
        Plan::Plain => 0,
        Plan::Prepare { close, .. } | Plan::Reuse { close, .. } => close.len(),
    }
}
