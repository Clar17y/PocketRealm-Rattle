"""The check of foreign code must refuse every new way to reach out of the program."""
import json
from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import foreign

LIB = '''//! A small package that stands in for a real one. "std::process" in a comment is nothing.
#![allow(dead_code)]
mod wire;
use std::io::{self, Read, Write};
use std::net::TcpStream;
use std::fmt;
/* nested /* std::fs::read("x") */ still a comment */
#[derive(Debug)]
pub struct Client { stream: TcpStream, quote: char }
impl Client {
    pub fn open(at: &str) -> io::Result<Client> {
        let text = "use std::fs; \\" std::env::var";
        let raw = r#"std::process::Command " "#;
        let bytes = b"\\"std::fs";
        assert!(text.len() + raw.len() + bytes.len() > 0);
        Ok(Client { stream: TcpStream::connect(at)?, quote: '"' })
    }
    pub fn name<'a>(&'a self, other: &'a str) -> &'a str { other }
}
'''
WIRE = "pub fn double(n: u32) -> u32 { n.wrapping_mul(2) }\n"


class ForeignTests(unittest.TestCase):
    def setUp(self):
        self.place = TemporaryDirectory()
        self.addCleanup(self.place.cleanup)
        self.folder = Path(self.place.name)
        self.write("src/lib.rs", LIB)
        self.write("src/wire.rs", WIRE)
        self.accept()

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

    def accept(self):
        """What a reader does after reading: write down the present state."""
        names = foreign.present(self.folder)
        listed = dict(files={name: foreign.digest(self.folder / name) for name in names}, ours={},
                      **foreign.lists(self.folder, names))
        (self.folder / "SOURCES.json").write_text(json.dumps(listed))
        return listed

    def rehash(self):
        """Somebody updates the hashes but does not read again."""
        path = self.folder / "SOURCES.json"
        listed = json.loads(path.read_text())
        listed["files"] = {name: foreign.digest(self.folder / name) for name in foreign.present(self.folder)}
        path.write_text(json.dumps(listed))

    def refuse(self, part):
        with self.assertRaises(foreign.Refused) as refused:
            foreign.check(self.folder)
        self.assertIn(part, str(refused.exception))

    def test_the_package_as_it_was_read(self):
        self.assertEqual(foreign.check(self.folder), 2)
        listed = json.loads((self.folder / "SOURCES.json").read_text())
        self.assertEqual(listed["outside"], ["std::io", "std::net::TcpStream", "std::net::TcpStream::connect"])
        self.assertEqual(listed["places"], {"src/lib.rs": {"TcpStream": 3, "connect": 1, "io": 2}})
        self.assertEqual(listed["macros"], ["assert"])

    def test_files(self):
        self.write("src/wire.rs", WIRE.replace("2)", "3)"))
        self.refuse("src/wire.rs: changed")
        self.write("src/wire.rs", WIRE)
        self.write("src/more.rs", "")
        self.refuse("src/more.rs: not on the list")
        (self.folder / "src/more.rs").unlink()
        (self.folder / "src/wire.rs").unlink()
        self.refuse("src/wire.rs: missing")
        if hasattr(os, "symlink") and os.name == "posix":
            os.symlink("lib.rs", self.folder / "src/wire.rs")
            self.refuse("a link")

    def test_what_we_have_added(self):
        """Our lines are taken out before the comparison. Our file has its own hash, and its words count like all others."""
        path = self.folder / "SOURCES.json"
        self.write("src/ours.rs", WIRE)
        listed = json.loads(path.read_text())
        listed["ours"] = {"src/ours.rs": foreign.digest(self.folder / "src/ours.rs")}
        path.write_text(json.dumps(listed))
        mine = "mod ours;\n"
        with patch.dict(foreign.ADDED, {"src/lib.rs": (mine.encode(),)}):
            self.refuse("src/lib.rs: changed")
            for text, right in ((mine + LIB, True), (mine + LIB + mine, False), (mine + LIB + "mod more;\n", False)):
                self.write("src/lib.rs", text)
                if right:
                    self.assertEqual(foreign.check(self.folder), 2)
                else:
                    self.refuse("src/lib.rs: changed")
            self.write("src/lib.rs", mine + LIB)
            self.write("src/ours.rs", WIRE + "use std::thread;\n")
            self.refuse("src/ours.rs: changed")
            listed["ours"]["src/ours.rs"] = foreign.digest(self.folder / "src/ours.rs")
            path.write_text(json.dumps(listed))
            self.refuse("std::thread")

    def test_new_places_that_reach_out(self):
        for code, part in {
            'fn f() { std::fs::read("x"); }': "std::fs::read",
            'fn f() { ::std :: /* */ fs :: read("x"); }': "std::fs::read",
            'use std::{env, fmt};': "std::env",
            'use std::{fmt, process::{Command as Quiet}};': "std::process::Command",
            'use std::io; fn f() { io::stdin(); }': "std::io::stdin",
            'use std::io as quiet; fn f() { quiet::stdin(); }': "std::io::stdin",
            'use std::thread;': "std::thread",
            'fn f() { std::time::SystemTime::now(); }': "std::time::SystemTime",
            'use std as calm;': "hides what is used",
            'use std::*;': "hides what is used",
            'use std::net::*;': "hides what is used",
            'use core::arch;': "core::arch",
            'use std::os::unix::net::UnixStream;': "UnixStream",
            'fn f(at: &str) { super::TcpStream::connect(at); }': "src/wire.rs",
            'use super::io; fn f() { io::stdin(); }': "src/wire.rs",
            'fn f() { crate::std::fs::read("x"); }': "std::fs::read",
            'use super::TcpStream as Calm; ': "src/wire.rs",
            'fn f() { unsafe { } }': "`unsafe`",
            'extern "C" { fn system(); }': "`extern`",
            'const T: &str = include_str!("/etc/passwd");': "include_str",
            'const T: &str = env!("HOME");': "env",
            'fn f() { println!("x"); }': "println",
            '#[path = "/tmp/x.rs"] mod x;': "attributes",
            '#[no_mangle] fn f() {}': "no_mangle",
            'macro_rules! m { ($a:ident) => { std::$a::read } }': "hides what is used",
            'macro_rules! m { ($a:ident) => { $a::fs::read } }': "$a::fs",
            'mod hidden;': "src/wire.rs: hidden",
            '// \u202e': "hidden character",
            'fn \u0430() {}': "other letters",
            "const Q: char = '\\''; fn f() { std::env::args(); } const R: char = '\\'';": "std::env::args",
            'const Q: &str = "\\\\"; fn f() { std::env::args(); } const R: &str = "\\\\";': "std::env::args",
            'fn r#f() { std::r#fs::read("x"); }': "std::fs::read",
        }.items():
            with self.subTest(code=code):
                self.write("src/wire.rs", WIRE + code + "\n")
                self.rehash()
                self.refuse(part)

    def test_what_only_computes_is_free(self):
        self.write("src/wire.rs", WIRE + "use std::collections::HashMap; use core::cmp::{max, Ordering};\n"
                   "fn f(a: &mut Vec<u8>) -> Vec<u8> { std::mem::take(a) }\n")
        self.rehash()
        self.assertEqual(foreign.check(self.folder), 2)


if __name__ == "__main__":
    unittest.main()
