(load "mini-antt/compiler.ss")
(load "mini-antt/emit.ss")

;; Manual translation of InstrTable.Bytes.value-le, with the recursive call
;; supplied as the accumulator of a right fold.
(define source
  '(lam xs (List Nat)
     (fold 0 (lam b Nat (lam a Nat (+ b (* 256 a)))) xs)))
(define-values (term type) (elaborate source))
(assert (equal? type '(pi (List Nat) Nat)))
(call-with-output-file "out/mini-antt/value-le.antt"
  (lambda (p)
    (fprintf p "~%abbrev decoded : List ℕ → ℕ~%decoded = ~a~%" (antt term '())))
  'replace)
(define raw (compile-core term))
(define interpreted (evaluate term '()))
(define residual ((run raw) '()))
(define lowered (eval (lower raw)))

(define cases
  '((empty)
    (zero 0)
    (low-first 1 2)
    (high-first 2 1)
    (leading-zero 42 0 0)
    (low-zero 0 42)
    (high-byte 255)
    (multibyte 239 205 171 137 103 69 35 1)
    (big 255 17 200 101 99 8 247 232 11 23 254 128 255 0 2 240)))

;; Positional weights give an oracle independent of the right fold.
(define (reference bytes)
  (do ([xs bytes (cdr xs)] [shift 0 (+ shift 8)]
       [total 0 (+ total (bitwise-arithmetic-shift-left (car xs) shift))])
      [(null? xs) total]))

(call-with-output-file "out/mini-antt/value-le.tsv"
  (lambda (port)
    (for-each
     (lambda (row)
       (let* ([name (car row)] [bytes (cdr row)]
              [input (fold-right (lambda (b xs) `(cons ,b ,xs)) '(empty Nat) bytes)]
              [semantic-input (evaluate (resolve input '()) '())]
              [answer (lowered bytes)])
         (unless (= (reference bytes) (apply-fn interpreted semantic-input)
                    (apply-fn residual semantic-input) answer)
           (error 'value-le "execution paths disagree" name))
         (fprintf port "~a\t~d" name answer)
         (for-each (lambda (b) (fprintf port "\t~d" b)) bytes)
         (newline port)))
     cases))
  'replace)
(display "PASS 9 value-le cases in interpreted, residual and lowered execution\n")
