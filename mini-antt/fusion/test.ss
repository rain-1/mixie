(load "mini-antt/compiler.ss")
(load "mini-antt/fusion/pass.ss")

(define (count-form name term)
  (if (pair? term)
      (+ (if (eq? (car term) name) 1 0)
         (count-form name (car term)) (count-form name (cdr term)))
      0))

(define dynamic (read-one "mini-antt/fusion/example.scm"))
(define captured
  '(lam k Nat (lam xs (List Nat)
     (fold k (lam x Nat (lam a Nat (+ (* k x) (* 10 a))))
       (fold (empty Nat)
             (lam x Nat (lam ys (List Nat)
               (cons (app (lam v Nat (+ v k)) x) ys)))
             xs)))))

(define (compare source args answer)
  (let* ([original (resolve source '())]
         [fused (fuse-fold-map source)]
         [raw (compile-core original)]
         [optimized (compile-core fused)]
         [plain (lower raw)]
         [emitted (lower optimized)])
    (assert (= 2 (count-form 'list-fold raw)))
    (assert (= 1 (count-form 'list-fold optimized)))
    (assert (= 1 (count-form 'cons plain)))
    (assert (= 0 (count-form 'cons emitted)))
    (for-each (lambda (expr)
                (assert (= answer (fold-left (lambda (f arg) (f arg))
                                             (eval expr) args))))
              (list plain emitted))))

(compare dynamic (list '()) 4)
(compare dynamic (list '(1 2 3)) 5098)
(compare captured (list 3 '(1 2)) 462)

(define (unchanged source)
  (assert (equal? (resolve source '()) (fuse-fold-map source))))
;; The two stuck folds in this type are extensionally equal, but their
;; neutral normal forms differ. Refuse to change the exported type.
(unchanged `(lam xs (List Nat) (lam ys (Vec Nat ,(cadddr dynamic)) ys)))
(unchanged
 '(lam xs (List Nat)
    (fold 0 (lam x Nat (lam a Nat (+ x a)))
      (fold (empty Nat)
            (lam x Nat (lam ys (List Nat)
              (cons (app (lam v Nat
                           (fold v (lam p Nat (lam b Nat (+ p b))) ys))
                         x)
                    ys)))
            xs))))
(unchanged
 '(lam xs (List Nat)
    (fold 0 (lam x Nat (lam a Nat (+ x a)))
      (fold (cons 1 (empty Nat))
            (lam x Nat (lam ys (List Nat)
              (cons (app (lam v Nat (+ v 7)) x) ys)))
            xs))))
(display "PASS checked fold/map fusion\n")
