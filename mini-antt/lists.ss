(load "mini-antt/compiler.ss")

(define compile-again (run ((run (mix mix-source mix-source)) evaluator)))

(define (check-list source expected-type expected)
  (let-values ([(term type) (elaborate source)])
    (let ([raw (compile-core term)])
      (assert (equal? expected-type type))
      (assert (equal? raw (mix evaluator term)))
      (assert (equal? raw (compile-again term)))
      (assert (equal? expected (normal (evaluate term '()) 0)))
      (assert (equal? expected (normal ((run raw) '()) 0)))
      (assert (equal? expected (normal (evaluate expected '()) 0)))
      (assert (equal? type (normal (infer expected '() '()) 0)))
      raw)))

(check-list '(List (U 0)) '(U 1) '(List (U 0)))
(check-list '(empty (U 0)) '(List (U 0)) '(empty (U 0)))
(check-list '(lam A (U 0) (lam x A (lam xs (List A) (cons x xs))))
            '(pi (U 0) (pi (var 0) (pi (List (var 1)) (List (var 2)))))
            '(lam (U 0) (lam (var 0) (lam (List (var 1)) (cons (var 1) (var 0))))))
(check-list '(lam xs (List Nat)
               (fold 0 (lam x Nat (lam a Nat (+ x a))) (cons 2 xs)))
            '(pi (List Nat) Nat)
            '(lam (List Nat)
               (+ 2 (fold 0 (lam Nat (lam Nat (+ (var 1) (var 0)))) (var 0)))))
(check-list '(fold Nat (lam x Nat (lam a (U 0) (List a))) (cons 9 (empty Nat)))
            '(U 0) '(List Nat))
(check-list '(fold 7 (lam x Nat (lam a Nat (+ x a))) (empty Nat)) 'Nat 7)

(define (check-lowered raw inputs oracle)
  (let ([residual ((run raw) '())]
        [ordinary (eval (lower raw))]
        [demand (eval (lower-demand raw))])
    (for-each (lambda (n)
                (assert (= (oracle n) (apply-fn residual n)
                           (run-nat ordinary n) (run-nat demand n))))
              inputs)))

(check-lowered
 (check-list '(lam n Nat
                (fold 3 (lam x Nat (lam a Nat (+ x (* 10 a))))
                      (cons n (cons 2 (empty Nat)))))
             '(pi Nat Nat) '(lam Nat (+ (var 0) 320)))
 '(0 7 11 100) (lambda (n) (+ 320 n)))

(define recursive-list
  '(lam n Nat
     (fold 0 (lam x Nat (lam total Nat (+ x total)))
           (rec (lam i Nat (List Nat)) (empty Nat)
                (lam i Nat (lam xs (List Nat) (cons i xs))) n))))
(let ([t (checked-unary recursive-list)])
  (check-lowered (check-list recursive-list '(pi Nat Nat) (normal (evaluate t '()) 0))
                 '(0 1 7 11 100) (lambda (n) (quotient (* n (- n 1)) 2))))

(define (reject-list source)
  (assert (guard (e [else (and (who-condition? e) (eq? (condition-who e) 'infer))])
            (elaborate source) #f)))
(for-each reject-list
          '((List 0) (empty 0) (cons Nat (empty Nat)) (cons 0 (nil Nat))
            (fold 0 (lam x Nat x) (empty Nat))
            (fold 0 (lam x (U 0) (lam a Nat a)) (empty Nat))
            (fold 0 (lam x Nat (lam a (U 0) 0)) (empty Nat))
            (fold 0 (lam x Nat (lam a Nat Nat)) (empty Nat))
            (fold 0 (lam x Nat (lam a Nat a)) (nil Nat))))
(display "PASS Mini-AnTT typed lists, neutral readback, right folds and projections\n")
