;; Independently print the checked inputs. Export the *residual* answers
;; (already compared to four implementations in the public corpus suite).
(load "mini-antt/compiler.ss")
(load "mini-antt/emit.ss")
(load "mini-antt/corpus/cases.ss")
(call-with-output-file "out/mini-antt/corpus.antt"
  (lambda (p)
    (for-each
     (lambda (row)
       (let* ([name (car row)] [t (checked-unary (caddr row))]
              [f ((run (compile-core t)) '())])
         (fprintf p "~%abbrev pub ~a : ℕ → ℕ~%~a = ~a~%" name name (antt t '()))
         (for-each
          (lambda (n)
            (let ([v (apply-fn f n)])
              (assert (= v ((list-ref row 4) n)))
              (fprintf p "~%pub check-~a-~d : (i : 𝕀) → ℕ [ i = 0 ↦ ~a ~d | i = 1 ↦ ~d ]~%check-~a-~d = λ i. ~d~%"
                       name n name n v name n v)))
          (cadddr row))))
     corpus-cases))
  'replace)
