(lambda (v0)
  (car (let ([limit (+ v0 1)]
             [initial '()]
             [step (lambda (v1) (lambda (v2) (cons (+ v0 v1) v2)))])
         (let next ([i 0] [a initial])
           (if (= i limit) a (next (+ i 1) ((step i) a)))))))
