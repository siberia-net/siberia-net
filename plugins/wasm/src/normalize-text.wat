(module
  ;; KARDON demo WASM plugin: normalize plain text.
  ;; Input is at offset 1024, output starts at 0. No imports, no WASI.
  (memory (export "memory") 2)
  (func (export "transform") (param $len i32) (result i32)
    (local $i i32)
    (local $o i32)
    (local $b i32)
    (local $prev_space i32)
    (local $prev_newline i32)
    (local.set $prev_space (i32.const 1))
    (local.set $prev_newline (i32.const 1))
    (block $done
      (loop $loop
        (br_if $done (i32.ge_u (local.get $i) (local.get $len)))
        (local.set $b (i32.load8_u (i32.add (i32.const 1024) (local.get $i))))
        (if (i32.eq (local.get $b) (i32.const 13))
          (then (local.set $b (i32.const 10))))
        (if (i32.eq (local.get $b) (i32.const 10))
          (then
            (if (i32.eqz (local.get $prev_newline))
              (then
                (if (i32.gt_u (local.get $o) (i32.const 0))
                  (then
                    (if (i32.eq (i32.load8_u (i32.sub (local.get $o) (i32.const 1))) (i32.const 32))
                      (then (local.set $o (i32.sub (local.get $o) (i32.const 1)))))))
                (i32.store8 (local.get $o) (i32.const 10))
                (local.set $o (i32.add (local.get $o) (i32.const 1)))))
            (local.set $prev_newline (i32.const 1))
            (local.set $prev_space (i32.const 1)))
          (else
            (if (i32.or (i32.eq (local.get $b) (i32.const 32)) (i32.eq (local.get $b) (i32.const 9)))
              (then
                (if (i32.eqz (local.get $prev_space))
                  (then
                    (i32.store8 (local.get $o) (i32.const 32))
                    (local.set $o (i32.add (local.get $o) (i32.const 1)))
                    (local.set $prev_space (i32.const 1)))))
              (else
                (i32.store8 (local.get $o) (local.get $b))
                (local.set $o (i32.add (local.get $o) (i32.const 1)))
                (local.set $prev_space (i32.const 0))
                (local.set $prev_newline (i32.const 0))))))
        (local.set $i (i32.add (local.get $i) (i32.const 1)))
        (br $loop)))
    (block $trim
      (loop $trim_loop
        (br_if $trim (i32.eqz (local.get $o)))
        (local.set $b (i32.load8_u (i32.sub (local.get $o) (i32.const 1))))
        (br_if $trim (i32.and (i32.ne (local.get $b) (i32.const 32)) (i32.ne (local.get $b) (i32.const 10))))
        (local.set $o (i32.sub (local.get $o) (i32.const 1)))
        (br $trim_loop)))
    (local.get $o))
)
