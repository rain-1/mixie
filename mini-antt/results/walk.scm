(lambda (v0)
  (let ([limit v0]
        [initial 42]
        [step (lambda (v1)
                (lambda (v2) (modulo (+ (* v2 17) 3) 65521)))])
    (let next ([i 0] [a initial])
      (if (= i limit) a (next (+ i 1) ((step i) a))))))
