;; Instantiate the generic AnTT law with independently rendered original
;; and transformed syntax. No normalization or numerical samples here.
(load "mini-antt/compiler.ss")
(load "mini-antt/fusion/pass.ss")
(load "mini-antt/emit.ss")

(define example (read-one "mini-antt/fusion/example.scm"))
(define original (resolve example '()))
(define fused (fuse-fold-map example))
(assert (not (equal? original fused)))
(call-with-output-file "out/mini-antt/fusion.antt"
  (lambda (p)
    (for-each (lambda (name term)
                (assert (equal? (normal (infer term '() '()) 0) '(pi (List Nat) Nat)))
                (fprintf p "~%abbrev ~a : List ℕ → ℕ~%~a = ~a~%" name name (antt term '())))
              '(before after) (list original fused))
    (display "
pub same : (xs : List ℕ) → before xs ≡ after xs
same xs = fold-map (λ v. v + 7) (λ x a. x + 10 * a) 4 xs
" p))
  'replace)
