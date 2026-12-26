            // Data for the offline selector. No frame values or process addresses.
            let opcode = pc.1 & 255;
            let second = if opcode > NATIVE && opcode <= NATIVE + u64::from(native::SHR)
                && opcode != NATIVE + u64::from(native::COMPARE) {
                self.w(pc, 1)
            } else {
                0
            };
            // Only a constant-pool operand tagged as a small natural is
            // eligible. Never serialize a frame value or a heap reference.
            let literal = if second != 0 && second & 3 == 0 {
                self.operand(fp, second as u32).as_nat().map_or(0, |v| v * 2 + 1)
            } else {
                0
            };
            eprintln!("MIXIE {} {} {} {}", at, pc.1, second, literal);
