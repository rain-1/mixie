(load "mini-antt/core.ss")
(load "mini-antt/lower.ss")

;; The generated compiler consumes checked, nameless syntax. Checking
;; and optional lowering are outside all three projections.
(define compiler-code (mix mix-source evaluator))
(define compile-core (run compiler-code))
(define (checked-unary e)
  (let-values ([(t ty) (elaborate e)])
    (unless (equal? ty '(pi Nat Nat))
      (error 'checked-unary "expected a closed Nat -> Nat term" ty))
    t))
(define (compile-nat e)
  (lower-demand (compile-core (checked-unary e))))
(define (run-nat f n)
  (unless (and (integer? n) (exact? n) (>= n 0))
    (error 'run-nat "expected an exact natural" n))
  (f n))
