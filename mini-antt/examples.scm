;; Every row is a closed unary Nat program. Only the syntax is static.
((triangle
  (lam n Nat
    (rec (lam i Nat Nat) 0
         (lam i Nat (lam a Nat (+ a (suc i))))
         n)))
 (walk
  (lam n Nat
    (rec (lam i Nat Nat) 42
         (lam i Nat (lam a Nat (% (+ (* a 17) 3) 65521)))
         n)))
 (indexed
  (lam n Nat
    (head (rec (lam i Nat (Vec Nat i)) (nil Nat)
               (lam i Nat (lam xs (Vec Nat i) (push (+ n i) xs)))
               (suc n)))))
 (higher
  (lam n Nat
    (app (rec (lam i Nat (pi a Nat Nat)) (lam a Nat a)
              (lam i Nat (lam f (pi a Nat Nat) (lam a Nat (app f (+ a n)))))
              n)
         1)))
 (poly
  (lam n Nat
    (app (app (lam A (U 0) (lam x A x)) Nat) n)))
 (shadow
  (lam x Nat (app (lam y Nat (app (lam x Nat (+ x y)) 7)) (* x 3)))))
