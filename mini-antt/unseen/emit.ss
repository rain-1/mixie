;; Export the original checked terms and the sealed keys, without evaluating them.
(load "mini-antt/core.ss")
(load "mini-antt/emit.ss")
(load "mini-antt/unseen/cases.ss")

(call-with-output-file "out/mini-antt/unseen-terms.antt"
  (lambda (p)
    (for-each
     (lambda (row)
       (let-values ([(term type) (elaborate (caddr row))])
         (unless (equal? type '(pi Nat Nat))
           (error 'unseen-emit "expected a closed Nat → Nat term" (car row) type))
         (let ([name (car row)])
           (fprintf p "~%abbrev pub ~a : ℕ → ℕ~%~a = ~a~%"
                    name name (antt term '())))))
     unseen-cases))
  'replace)

(call-with-output-file "out/mini-antt/unseen-keys.tsv"
  (lambda (p)
    (for-each
     (lambda (row)
       (for-each (lambda (n) (fprintf p "~a\t~d~%" (car row) n))
                 (cadddr row)))
     unseen-cases))
  'replace)
