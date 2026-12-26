(lam n Nat
  (rec (lam i Nat Nat)
       0
       (lam i Nat (lam a Nat (+ a (suc i))))
       n))
