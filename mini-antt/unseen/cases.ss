;; Each row is (id family surface-expression inputs oracle).
(define unseen-inputs '(0 1 2 5 13 32 64))
(define unseen-cases
  (list
   (list 'alternating-checksum 'lists
         '(lam n Nat
            (fold
              0
              (lam x Nat (lam a Nat (% (+ x (* 2 a)) 97)))
              (rec (lam index Nat (List Nat))
                (empty Nat)
                (lam i Nat
                  (lam xs (List Nat)
                    (cons (% (+ (* i i) 3) 11) xs)))
                n)))
         unseen-inputs
         (lambda (n)
           (do ([i 0 (+ i 1)]
                [a 0 (modulo (+ (modulo (+ (* i i) 3) 11) (* 2 a)) 97)])
               ((= i n) a))))
   (list 'even-list-length 'lists
         '(lam n Nat
            (fold
              0
              (lam x Nat (lam a Nat (suc a)))
              (fold
                (empty Nat)
                (lam x Nat
                  (lam xs (List Nat)
                    (rec (lam index Nat (List Nat))
                      (cons x xs)
                      (lam choice Nat
                        (lam skipped (List Nat) xs))
                      (% x 2))))
                (rec (lam index Nat (List Nat))
                  (empty Nat)
                  (lam i Nat
                    (lam xs (List Nat) (cons (+ i 1) xs)))
                  n))))
         unseen-inputs
         (lambda (n) (quotient n 2)))
   (list 'adjacent-rise-count 'lists
         '(lam n Nat
            (app
              (fold
                (lam prev Nat 0)
                (lam x Nat
                  (lam rest (pi v Nat Nat)
                    (lam prev Nat
                      (+
                        (app rest x)
                        (rec (lam index Nat Nat)
                          0
                          (lam j Nat
                            (lam r Nat
                              (rec (lam index Nat Nat)
                                1
                                (lam choice Nat
                                  (lam skipped Nat r))
                                (% (+ j (+ 8 (* 7 x))) 8))))
                          prev)))))
                (rec (lam index Nat (List Nat))
                  (empty Nat)
                  (lam i Nat
                    (lam xs (List Nat)
                      (cons (% (+ (* 3 i) 1) 7) xs)))
                  n))
              7))
         unseen-inputs
         (lambda (n)
           (let loop ([i (- n 1)] [previous 7] [rises 0])
             (if (< i 0) rises
                 (let ([x (modulo (+ (* 3 i) 1) 7)])
                   (loop (- i 1) x (+ rises (if (< x previous) 1 0))))))))
   (list 'flatten-weighted-groups 'lists
         '(lam n Nat
            (fold
              0
              (lam group (List Nat)
                (lam total Nat
                  (+
                    total
                    (fold
                      0
                      (lam x Nat (lam acc Nat (+ (* x x) acc)))
                      group))))
              (rec (lam index Nat (List (List Nat)))
                (empty (List Nat))
                (lam i Nat
                  (lam xs (List (List Nat))
                    (cons
                      (rec (lam index Nat (List Nat))
                        (empty Nat)
                        (lam j Nat
                          (lam items (List Nat)
                            (cons (% (+ i 2) 5) items)))
                        (% i 4))
                      xs)))
                n)))
         unseen-inputs
         (lambda (n)
           (do ([i 0 (+ i 1)]
                [sum 0 (+ sum (* (modulo i 4) (expt (modulo (+ i 2) 5) 2)))])
               ((= i n) sum))))
   (list 'divisible-grid 'nested
         '(lam n Nat
            (rec (lam index Nat Nat)
              0
              (lam i Nat
                (lam total Nat
                  (+
                    total
                    (rec (lam index Nat Nat)
                      0
                      (lam j Nat
                        (lam hits Nat
                          (rec (lam index Nat Nat)
                            (suc hits)
                            (lam choice Nat
                              (lam skipped Nat hits))
                            (% (+ (suc i) (suc j)) 7))))
                      n))))
              n))
         unseen-inputs
         (lambda (n)
           (do ([i 1 (+ i 1)]
                [hits 0 (+ hits (- (quotient (+ i n) 7) (quotient i 7)))])
               ((> i n) hits))))
   (list 'modular-power-sum 'nested
         '(lam n Nat
            (rec (lam index Nat Nat)
              0
              (lam i Nat
                (lam total Nat
                  (%
                    (+
                      total
                      (rec (lam index Nat Nat)
                        1
                        (lam j Nat
                          (lam power Nat
                            (% (* (suc i) power) 89)))
                        (suc i)))
                    89)))
              n))
         unseen-inputs
         (lambda (n)
           (define (power a k)
             (if (= k 0) 1
                 (let ([half (power a (quotient k 2))])
                   (modulo (* half half (if (odd? k) a 1)) 89))))
           (do ([i 1 (+ i 1)] [total 0 (modulo (+ total (power i i)) 89)])
               ((> i n) total))))
   (list 'growing-parity-rows 'nested
         '(lam n Nat
            (rec (lam index Nat Nat)
              1
              (lam i Nat
                (lam state Nat
                  (rec (lam index Nat Nat)
                    state
                    (lam j Nat
                      (lam value Nat
                        (% (+ (* 3 value) (% (+ i j) 2)) 101)))
                    (% i 5))))
              n))
         unseen-inputs
         (lambda (n)
           (let outer ([i 0] [state 1])
             (if (= i n) state
                 (let inner ([j 0] [value state])
                   (if (= j (modulo i 5)) (outer (+ i 1) value)
                       (inner (+ j 1) (modulo (+ (* 3 value) (modulo (+ i j) 2)) 101))))))))
   (list 'pairwise-distance 'nested
         '(lam n Nat
            (rec (lam index Nat Nat)
              0
              (lam i Nat
                (lam sum Nat
                  (+
                    sum
                    (rec (lam index Nat Nat)
                      0
                      (lam j Nat (lam row Nat (+ row (suc j))))
                      i))))
              n))
         unseen-inputs
         (lambda (n) (quotient (* n (- n 1) (+ n 1)) 6)))
   (list 'reverse-list-fingerprint 'composition
         '(lam n Nat
            (fold
              0
              (lam x Nat (lam a Nat (% (+ x (* 5 a)) 103)))
              (app
                (fold
                  (lam tail (List Nat) tail)
                  (lam x Nat
                    (lam append-tail (pi v (List Nat) (List Nat))
                      (lam tail (List Nat)
                        (app append-tail (cons x tail)))))
                  (rec (lam index Nat (List Nat))
                    (empty Nat)
                    (lam i Nat
                      (lam xs (List Nat) (cons (% (+ i 1) 7) xs)))
                    n))
                (empty Nat))))
         unseen-inputs
         (lambda (n)
           (let loop ([i (- n 1)] [acc 0])
             (if (< i 0) acc
                 (loop (- i 1) (modulo (+ (modulo (+ i 1) 7) (* 5 acc)) 103))))))
   (list 'histogram-collisions 'composition
         '(lam n Nat
            (app
              (lam hist (pi v Nat Nat)
                (rec (lam index Nat Nat)
                  0
                  (lam key Nat
                    (lam total Nat
                      (app
                        (lam count Nat (+ total (* count count)))
                        (app hist key))))
                  7))
              (fold
                (lam key Nat 0)
                (lam x Nat
                  (lam freq (pi v Nat Nat)
                    (lam key Nat
                      (+
                        (app freq key)
                        (rec (lam index Nat Nat)
                          1
                          (lam choice Nat (lam skipped Nat 0))
                          (% (+ x (* 6 key)) 7))))))
                (rec (lam index Nat (List Nat))
                  (empty Nat)
                  (lam i Nat
                    (lam xs (List Nat) (cons (% (* i i) 7) xs)))
                  n))))
         unseen-inputs
         (lambda (n)
           (let ([counts (make-vector 7 0)])
             (do ([i 0 (+ i 1)]) ((= i n))
               (let ([key (modulo (* i i) 7)])
                 (vector-set! counts key (+ 1 (vector-ref counts key)))))
             (apply + (map (lambda (k) (* k k)) (vector->list counts))))))
   (list 'suffix-sum-energy 'composition
         '(lam n Nat
            (fold
              0
              (lam x Nat (lam sum Nat (% (+ sum (* x x)) 109)))
              (fold
                (empty Nat)
                (lam x Nat
                  (lam sums (List Nat)
                    (cons
                      (+
                        x
                        (fold
                          0
                          (lam y Nat (lam ignored Nat y))
                          sums))
                      sums)))
                (rec (lam index Nat (List Nat))
                  (empty Nat)
                  (lam i Nat
                    (lam xs (List Nat) (cons (% (+ i 2) 5) xs)))
                  n))))
         unseen-inputs
         (lambda (n)
           (let loop ([i 0] [suffix 0] [energy 0])
             (if (= i n) energy
                 (let ([next (+ suffix (modulo (+ i 2) 5))])
                   (loop (+ i 1) next (modulo (+ energy (* next next)) 109)))))))
   (list 'interleaved-odd-positions 'composition
         '(lam n Nat
            (app
              (fold
                (lam parity Nat 0)
                (lam x Nat
                  (lam tail (pi v Nat Nat)
                    (lam parity Nat
                      (+
                        (rec (lam index Nat Nat)
                          0
                          (lam choice Nat (lam skipped Nat x))
                          parity)
                        (app tail (% (suc parity) 2))))))
                (fold
                  (empty Nat)
                  (lam x Nat
                    (lam xs (List Nat)
                      (cons x (cons (* x x) xs))))
                  (rec (lam index Nat (List Nat))
                    (empty Nat)
                    (lam i Nat
                      (lam xs (List Nat)
                        (cons (% (+ i 1) 13) xs)))
                    n)))
              0))
         unseen-inputs
         (lambda (n)
           (do ([i 0 (+ i 1)] [result 0 (+ result (expt (modulo (+ i 1) 13) 2))])
               ((= i n) result))))
   (list 'arithmetic-tape 'evaluator
         '(lam n Nat
            (fold
              3
              (lam code Nat
                (lam acc Nat
                  (app
                    (lam operand Nat
                      (rec (lam index Nat Nat)
                        (% (+ acc operand) 97)
                        (lam tag Nat
                          (lam skipped Nat
                            (rec (lam index Nat Nat)
                              (% (* acc (suc operand)) 97)
                              (lam choice Nat
                                (lam skipped Nat
                                  (% (+ (* acc acc) operand) 97)))
                              tag)))
                        (% code 3)))
                    (% code 7))))
              (rec (lam index Nat (List Nat))
                (empty Nat)
                (lam i Nat
                  (lam xs (List Nat)
                    (cons (+ (* i i) (suc i)) xs)))
                n)))
         unseen-inputs
         (lambda (n)
           (do ([i 0 (+ i 1)]
                [acc 3
                 (let* ([code (+ (* i i) i 1)] [operand (modulo code 7)])
                   (modulo
                    (case (modulo code 3)
                      [(0) (+ acc operand)] [(1) (* acc (+ operand 1))]
                      [else (+ (* acc acc) operand)]) 97))])
               ((= i n) acc))))
   (list 'register-tape 'evaluator
         '(lam n Nat
            (fold
              34
              (lam tag Nat
                (lam registers Nat
                  (app
                    (lam left Nat
                      (app
                        (lam right Nat
                          (rec (lam index Nat Nat)
                            (+
                              (* 17 (% (+ left right) 16))
                              (* 16 (% (* 16 right) 17)))
                            (lam tag Nat
                              (lam skipped Nat
                                (rec (lam index Nat Nat)
                                  (+
                                    (* 17 right)
                                    (* 16 (% (* 16 left) 17)))
                                  (lam choice Nat
                                    (lam skipped Nat
                                      (+
                                        (* 17 left)
                                        (*
                                          16
                                          (%
                                            (*
                                              16
                                              (% (suc right) 16))
                                            17)))))
                                  tag)))
                            tag))
                        (% registers 17)))
                    (% registers 16))))
              (rec (lam index Nat (List Nat))
                (empty Nat)
                (lam i Nat
                  (lam xs (List Nat) (cons (% (+ i 1) 3) xs)))
                n)))
         unseen-inputs
         (lambda (n)
           (let loop ([i 0] [left 2] [right 0])
             (if (= i n)
                 (+ (* 17 left) (* 16 (modulo (* 16 right) 17)))
                 (case (modulo (+ i 1) 3)
                   [(0) (loop (+ i 1) (modulo (+ left right) 16) right)]
                   [(1) (loop (+ i 1) right left)]
                   [else (loop (+ i 1) left (modulo (+ right 1) 16))])))))
   (list 'postfix-window 'evaluator
         '(lam n Nat
            (app
              (fold
                (lam pick Nat
                  (rec (lam index Nat Nat)
                    1
                    (lam choice Nat (lam skipped Nat 0))
                    pick))
                (lam code Nat
                  (lam stack (pi pick Nat Nat)
                    (app
                      (lam top Nat
                        (app
                          (lam below Nat
                            (rec (lam index Nat (pi pick Nat Nat))
                              (lam pick Nat
                                (rec (lam index Nat Nat)
                                  code
                                  (lam choice Nat
                                    (lam skipped Nat top))
                                  pick))
                              (lam tag Nat
                                (lam skipped (pi pick Nat Nat)
                                  (rec (lam index Nat
                                      (pi pick Nat Nat))
                                    (lam pick Nat
                                      (rec (lam index Nat Nat)
                                        (% (+ top below) 17)
                                        (lam choice Nat
                                          (lam skipped Nat code))
                                        pick))
                                    (lam choice Nat
                                      (lam skipped (pi pick Nat Nat)
                                        (lam pick Nat
                                          (rec (lam index Nat Nat)
                                            below
                                            (lam choice Nat
                                              (lam skipped Nat
                                                (%
                                                  (* top code)
                                                  17)))
                                            pick))))
                                    tag)))
                              (% code 3)))
                          (app stack 1)))
                      (app stack 0))))
                (rec (lam index Nat (List Nat))
                  (empty Nat)
                  (lam i Nat
                    (lam xs (List Nat) (cons (% (+ i 2) 7) xs)))
                  n))
              0))
         unseen-inputs
         (lambda (n)
           (let loop ([i 0] [top 1] [below 0])
             (if (= i n) top
                 (let ([code (modulo (+ i 2) 7)])
                   (case (modulo code 3)
                     [(0) (loop (+ i 1) code top)]
                     [(1) (loop (+ i 1) (modulo (+ top below) 17) code)]
                     [else (loop (+ i 1) below (modulo (* top code) 17))]))))))
   (list 'expression-algebra 'evaluator
         '(lam n Nat
            (app
              (app
                (app
                  (rec (lam index Nat
                      (pi literal (pi v Nat Nat)
                        (pi plus (pi x Nat (pi y Nat Nat))
                          (pi times (pi x Nat (pi y Nat Nat))
                            Nat))))
                    (lam literal (pi v Nat Nat)
                      (lam plus (pi x Nat (pi y Nat Nat))
                        (lam times (pi x Nat (pi y Nat Nat))
                          (app literal 1))))
                    (lam i Nat
                      (lam tree (pi literal (pi v Nat Nat)
                          (pi plus (pi x Nat (pi y Nat Nat))
                            (pi times (pi x Nat (pi y Nat Nat))
                              Nat)))
                        (lam literal (pi v Nat Nat)
                          (lam plus (pi x Nat (pi y Nat Nat))
                            (lam times (pi x Nat (pi y Nat Nat))
                              (app
                                (lam left Nat
                                  (app
                                    (lam right Nat
                                      (rec (lam index Nat Nat)
                                        (app
                                          (app plus left)
                                          right)
                                        (lam choice Nat
                                          (lam skipped Nat
                                            (app
                                              (app times right)
                                              left)))
                                        (% i 2)))
                                    (app literal (% (+ i 2) 7))))
                                (app
                                  (app (app tree literal) plus)
                                  times)))))))
                    n)
                  (lam x Nat (suc x)))
                (lam x Nat (lam y Nat (% (+ x (* 2 y)) 79))))
              (lam x Nat (lam y Nat (% (* x y) 79)))))
         unseen-inputs
         (lambda (n)
           (define (eval-tree tree)
             (case (car tree)
               [(literal) (+ (cadr tree) 1)]
               [(plus) (modulo (+ (eval-tree (cadr tree)) (* 2 (eval-tree (caddr tree)))) 79)]
               [(times) (modulo (* (eval-tree (cadr tree)) (eval-tree (caddr tree))) 79)]))
           (let build ([i 0] [tree '(literal 1)])
             (if (= i n) (eval-tree tree)
                 (let ([leaf (list 'literal (modulo (+ i 2) 7))])
                   (build (+ i 1)
                          (if (even? i) (list 'plus tree leaf) (list 'times leaf tree))))))))))
