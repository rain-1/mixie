(lambda (v0)
  ((let ([limit v0]
         [initial (lambda (v1) v1)]
         [step (lambda (v1)
                 (lambda (v2) (lambda (v3) (v2 (+ v3 v0)))))])
     (let next ([i 0] [a initial])
       (if (= i limit) a (next (+ i 1) ((step i) a)))))
    1))
