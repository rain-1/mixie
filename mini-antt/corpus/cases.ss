;; Each entry is (id family surface-expression inputs oracle).
(define corpus-cases
  (list
   (list 'shifted-remainder 'arithmetic
         '(lam n Nat (% (+ (* 7 n) 5) (suc n)))
         '(0 1 2 3 7 11 64 257 1180591620717411303424)
         (lambda (n) (modulo -2 (+ n 1))))
   (list 'zero-divisor 'arithmetic
         '(lam n Nat (% (+ n 9) n))
         '(0 1 2 3 7 9 10 64 1180591620717411303424)
         (lambda (n) (if (zero? n) 9 (modulo 9 n))))
   (list 'square-gap 'arithmetic
         '(lam n Nat (% (* (suc n) (suc n)) (+ (* 2 n) 1)))
         '(0 1 2 3 7 11 64 257 1180591620717411303424)
         (lambda (n) (modulo (* n n) (+ 1 n n))))
   (list 'sum-odd 'recursion
         '(lam n Nat
            (rec (lam i Nat Nat) 0
                 (lam i Nat (lam a Nat (+ a (suc (* 2 i))))) n))
         '(0 1 2 3 7 11 31 64 257)
         (lambda (n) (* n n)))
   (list 'weighted-triangle 'recursion
         '(lam n Nat
            (rec (lam i Nat Nat) 1
                 (lam i Nat (lam a Nat (+ a (* 3 (suc i))))) n))
         '(0 1 2 3 7 11 31 64 257)
         (lambda (n) (+ 1 (* 3 (quotient (* n (+ n 1)) 2)))))
   (list 'radix-run 'recursion
         '(lam n Nat
            (rec (lam i Nat Nat) 0
                 (lam i Nat (lam a Nat (+ 2 (* 3 a)))) n))
         '(0 1 2 3 7 11 31 64 257)
         (lambda (n) (- (expt 3 n) 1)))
   (list 'function-iterate 'higher-order
         '(lam n Nat
            (app (rec (lam i Nat (pi x Nat Nat)) (lam x Nat x)
                      (lam i Nat (lam f (pi x Nat Nat)
                        (lam x Nat (app f (+ x 4))))) n) 3))
         '(0 1 2 3 7 11 31 64 257)
         (lambda (n) (+ (* 4 n) 3)))
   (list 'captured-doubling 'higher-order
         '(lam n Nat
            (app (lam f (pi x Nat Nat) (app f (app f 2)))
                 (lam x Nat (+ n (* 2 x)))))
         '(0 1 2 3 7 11 64 257 1180591620717411303424)
         (lambda (n) (+ (* 3 n) 8)))
   (list 'polymorphic-function 'higher-order
         '(lam n Nat
            (app (app (app (app (lam A (U 0)
                              (lam x A (lam y A x)))
                           (pi z Nat Nat))
                      (lam z Nat (* z z)))
                 (lam z Nat 99)) n))
         '(0 1 2 3 7 11 64 257)
         (lambda (n) (* n n)))
   (list 'indexed-last-square 'indexed
         '(lam n Nat
            (head (rec (lam i Nat (Vec Nat i)) (nil Nat)
                       (lam i Nat (lam xs (Vec Nat i) (push (* i i) xs)))
                       (suc n))))
         '(0 1 2 3 7 11 31 64 257)
         (lambda (n) (* n n)))
   (list 'indexed-accumulated-head 'indexed
         '(lam n Nat
            (head (rec (lam i Nat (Vec Nat (suc i))) (push 7 (nil Nat))
                       (lam i Nat (lam xs (Vec Nat (suc i))
                         (push (+ (head xs) (* 2 i)) xs))) n)))
         '(0 1 2 3 7 11 31 64 257)
         (lambda (n) (+ 7 (* n (- n 1)))))
   (list 'indexed-empty-branch 'indexed
         '(lam n Nat
            (head (rec (lam i Nat (Vec Nat 1)) (push 19 (nil Nat))
                       (lam i Nat (lam xs (Vec Nat 1)
                         (push (+ (* 2 i) 1) (nil Nat)))) n)))
         '(0 1 2 3 7 11 31 64 257)
         (lambda (n) (if (zero? n) 19 (- (* 2 n) 1))))))
