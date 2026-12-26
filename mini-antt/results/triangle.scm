(lambda (v0)
  (let ([limit v0]
        [initial 0]
        [step (lambda (v1) (lambda (v2) (+ v2 (+ v1 1))))])
    (let next ([i 0] [a initial])
      (if (= i limit) a (next (+ i 1) ((step i) a))))))
