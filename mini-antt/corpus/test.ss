(load "mini-antt/compiler.ss")
(load "mini-antt/corpus/cases.ss")

(define (validate-corpus rows)
  (let loop ([remaining rows] [seen '()])
    (unless (null? remaining)
      (let ([row (car remaining)])
        (unless (and (list? row) (= (length row) 5)
                     (symbol? (car row)) (symbol? (cadr row))
                     (pair? (cadddr row)) (list? (cadddr row))
                     (for-all (lambda (n) (and (integer? n) (exact? n) (>= n 0)))
                              (cadddr row))
                     (procedure? (list-ref row 4)))
          (error 'validate-corpus "invalid corpus row" row))
        (when (memq (car row) seen)
          (error 'duplicate-corpus-id "duplicate corpus ID" (car row)))
        (loop (cdr remaining) (cons (car row) seen))))))

(define (check-corpus-case row)
  (let* ([id (car row)] [term (checked-unary (caddr row))]
         [raw (compile-core term)]
         [interp (evaluate term '())]
         [mix-value ((run raw) '())]
         [lowered (eval (lower raw))]
         [optimized (eval (lower-demand raw))]
         [oracle (list-ref row 4)])
    (for-each
     (lambda (n)
       (let ([expected (oracle n)])
         (for-each
          (lambda (result)
            (unless (equal? expected (cdr result))
              (error 'corpus-mismatch "unexpected result"
                     id n (car result) expected (cdr result))))
          (list (cons 'interpreter (apply-fn interp n))
                (cons 'raw-mixie (apply-fn mix-value n))
                (cons 'lowered (run-nat lowered n))
                (cons 'optimized (run-nat optimized n))))))
     (cadddr row))))

(define (expect-corpus-rejection who thunk)
  (unless (guard (condition
                  [else (and (who-condition? condition)
                             (eq? (condition-who condition) who))])
            (thunk)
            #f)
    (error 'expect-corpus-rejection "missing or incorrect rejection" who)))

(validate-corpus corpus-cases)
(assert (>= (length corpus-cases) 12))
(define corpus-families
  (fold-left (lambda (families row)
               (if (memq (cadr row) families) families (cons (cadr row) families)))
             '() corpus-cases))
(assert (>= (length corpus-families) 4))
(for-each check-corpus-case corpus-cases)
(expect-corpus-rejection 'duplicate-corpus-id
  (lambda () (validate-corpus (cons (car corpus-cases) corpus-cases))))
(expect-corpus-rejection 'corpus-mismatch
  (lambda ()
    (check-corpus-case
     `(false-expectation control (lam n Nat (suc n)) (0) ,(lambda (n) n)))))
(printf "PASS ~d public corpus cases and two negative controls~%" (length corpus-cases))
