(lam xs (List Nat)
  (fold 0 (lam b Nat (lam a Nat (+ b (* 256 a)))) xs))
