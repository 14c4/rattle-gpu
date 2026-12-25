// Bulk copies, fills and comparisons (upstream's logic/semantics/denotation/src/Bulk.antt), as loops over bytes: the
// addresses can have any alignment, and the count is known only when the code runs.
//
// The labels start with $Bulk, so that --proof knows these loops. The model of PTX has no theorem about them.

use crate::emit::{Compiler, Kind, Lower, no};
use mir::{BulkOp, List, Local, Operand};

impl<'p> Compiler<'p> {
    /// The operands are the target, the source or the byte, and the count. Or the left side, the right one, and the count.
    pub fn bulk(&mut self, target: Local, op: BulkOp, operands: &List<'_, Operand>) -> Lower<()> {
        let mut given: Vec<Operand> = Vec::new();
        for operand in operands.clone() {
            given.push(operand);
        }
        if given.len() != 3 {
            return no("a bulk operation without three operands");
        }
        let first = self.value(given[0])?;
        let second = self.value(given[1])?;
        let count = self.value(given[2])?;
        let number = self.label();
        let compares = matches!(op, BulkOp::CompareBytes);
        let answer = self.temp(Kind::B32);
        if compares {
            self.line(format!("mov.b32 {}, 0;", answer).as_str());
        }
        // With no bytes, the pointers may lead anywhere, so nothing is checked.
        let none = self.pred();
        self.line(format!("setp.eq.u64 {}, {}, 0;", none, count).as_str());
        self.line(format!("@{} bra $Bulk{}_end;", none, number).as_str());
        if !compares {
            self.check_frame(given[0], first.as_str());
        }

        let left = self.temp(Kind::B64);
        let at = self.temp(Kind::B64);
        let step = self.temp(Kind::B64);
        // How many bytes are left is each thread's own number, as in keep_per_thread.
        let zero = self.zeros().1;
        self.line(format!("add.u64 {}, {}, {};", left, count, self.name_of(Kind::B64, zero)).as_str());
        if matches!(op, BulkOp::CopyBytes) {
            // The two may overlap. If the target comes after the source, the last byte goes first.
            let after = self.pred();
            let last = self.temp(Kind::B64);
            self.line(format!("setp.gt.u64 {}, {}, {};", after, first, second).as_str());
            self.line(format!("sub.u64 {}, {}, 1;", last, left).as_str());
            self.line(format!("selp.b64 {}, {}, 0, {};", at, last, after).as_str());
            self.line(format!("selp.b64 {}, 0xffffffffffffffff, 1, {};", step, after).as_str());
        } else {
            self.line(format!("mov.b64 {}, 0;", at).as_str());
            self.line(format!("mov.b64 {}, 1;", step).as_str());
        }

        self.line(format!("$Bulk{}:", number).as_str());
        let here = self.temp(Kind::B64);
        let byte = self.temp(Kind::B32);
        self.line(format!("add.u64 {}, {}, {};", here, first, at).as_str());
        if matches!(op, BulkOp::FillBytes) {
            self.line(format!("st.u8 [{}], {};", here, second).as_str());
        } else {
            let there = self.temp(Kind::B64);
            self.line(format!("add.u64 {}, {}, {};", there, second, at).as_str());
            self.line(format!("ld.u8 {}, [{}];", byte, there).as_str());
            if compares {
                let mine = self.temp(Kind::B32);
                let same = self.pred();
                let less = self.pred();
                self.line(format!("ld.u8 {}, [{}];", mine, here).as_str());
                self.line(format!("setp.eq.u32 {}, {}, {};", same, mine, byte).as_str());
                self.line(format!("@{} bra $Bulk{}_next;", same, number).as_str());
                // The first bytes that differ decide, as numbers without a sign.
                self.line(format!("setp.lt.u32 {}, {}, {};", less, mine, byte).as_str());
                self.line(format!("selp.b32 {}, 0xffffffff, 1, {};", answer, less).as_str());
                self.line(format!("bra $Bulk{}_end;", number).as_str());
                self.line(format!("$Bulk{}_next:", number).as_str());
            } else {
                self.line(format!("st.u8 [{}], {};", here, byte).as_str());
            }
        }
        let more = self.pred();
        self.line(format!("add.u64 {}, {}, {};", at, at, step).as_str());
        self.line(format!("sub.u64 {}, {}, 1;", left, left).as_str());
        self.line(format!("setp.ne.u64 {}, {}, 0;", more, left).as_str());
        self.line(format!("@{} bra $Bulk{};", more, number).as_str());
        self.line(format!("$Bulk{}_end:", number).as_str());
        if compares { self.set(target, answer.as_str()) } else { Ok(()) }
    }
}
