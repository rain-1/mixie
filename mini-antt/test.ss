(load "mini-antt/compiler.ss")
(load "mini-antt/emit.ss")
(define examples (read-one "mini-antt/examples.scm"))
(define generator (mix mix-source mix-source))
(define cogen (run generator))
(assert (equal? (cogen mix-source) generator))
(assert (equal? (cogen evaluator) compiler-code))
(define compile-again (run (cogen evaluator)))

(define (save path form)
  (call-with-output-file (string-append "out/mini-antt/" path)
    (lambda (p) (pretty-print form p)) 'replace))
(save "compiler.scm" (one-input compiler-code))
(save "generator.scm" (one-input generator))

;; Check conversion at open terms, not just numerical observations.
(define (nf e)
  (let-values ([(t ty) (elaborate e)])
    (let ([v (normal (evaluate t '()) 0)])
      (assert (equal? v (normal ((run (compile-core t)) '()) 0)))
      (assert (equal? v (normal (evaluate v '()) 0)))
      (assert (equal? ty (normal (infer v '() '()) 0)))
      v)))
(assert (equal? (nf '(lam A (U 0) (lam x A x))) '(lam (U 0) (lam (var 0) (var 0)))))
(assert (equal? (nf '(lam T (U 0) (lam v T v))) (nf '(lam A (U 0) (lam a A a)))))
(assert (equal? (nf '(app (lam A (U 1) A) (U 0))) '(U 0)))
(assert (equal? (nf '(lam n Nat
                       (app (lam xs (Vec Nat (suc n)) (head xs))
                            (push 5 (rec (lam i Nat (Vec Nat i)) (nil Nat)
                                         (lam i Nat (lam a (Vec Nat i) (push i a))) n)))))
                '(lam Nat 5)))
(assert (equal? (nf '(app (lam v (Vec Nat (+ 1 1)) (head v))
                         (push 42 (push 17 (nil Nat))))) 42))
(assert (equal? (nf '(lam x Nat (lam f (pi t Nat Nat) (app f x))))
                '(lam Nat (lam (pi Nat Nat) (app (var 0) (var 1))))))
(assert (equal? (nf '(lam n Nat (rec (lam i Nat Nat) 0
                                      (lam i Nat (lam a Nat (suc a))) (suc n))))
                '(lam Nat (suc (rec (lam Nat Nat) 0 (lam Nat (lam Nat (suc (var 0)))) (var 0))))))
(assert (equal? (nf '(rec (lam k Nat (U 0)) Nat
                           (lam k Nat (lam A (U 0) (Vec A 1))) 2)) '(Vec (Vec Nat 1) 1)))
(for-each (lambda (item) (nf (cadr item))) examples)

(define (reject who thunk)
  (unless (guard (e [else (and (who-condition? e) (eq? (condition-who e) who))])
            (thunk) #f)
    (error 'reject "missing or wrong refusal" who)))
(for-each
 (lambda (e) (reject 'resolve (lambda () (elaborate e))))
 '(-1 1/2 4.0 (U -1) (var 0) (app 1) (lam x Nat y) (lam Nat Nat 1)
   (if 1 2 3) (quote 4) (begin (exit)) (suc 1 . 2)))
(for-each
 (lambda (e) (reject 'infer (lambda () (elaborate e))))
 '((app 2 3) (pi x 5 Nat) (pi n Nat n) (lam n 5 n) (+ 1 Nat)
   (app (lam A (U 0) 0) (U 0)) (lam x Nat (app x x))
   (head (nil Nat)) (push Nat (nil Nat)) (Vec Nat Nat) (nil 1)
   (lam n Nat (lam v (Vec Nat n) (head v)))
   (app (lam v (Vec Nat 2) (head v)) (push 1 (nil Nat)))
   (rec (lam i Nat Nat) Nat (lam i Nat (lam a Nat a)) 1)
   (rec (lam i Nat 0) 0 (lam i Nat (lam a Nat a)) 1)
   (rec (lam i Nat (Vec Nat i)) (nil Nat) (lam i Nat (lam a (Vec Nat i) a)) 4)))
(reject 'checked-unary (lambda () (compile-nat '(lam A (U 0) A))))
(reject 'run-nat (lambda () (run-nat values -1)))
(reject 'lower (lambda () (lower '(walk x))))

(define (reference name n)
  (case name
    [(triangle) (quotient (* n (+ n 1)) 2)]
    [(walk) (let loop ([i n] [x 42])
              (if (zero? i) x (loop (- i 1) (modulo (+ (* x 17) 3) 65521))))]
    [(indexed) (* 2 n)]
    [(higher) (+ 1 (* n n))]
    [(poly) n]
    [(shadow) (+ 7 (* 3 n))]
    [else (error 'reference "missing formula" name)]))

(define (check-program source inputs oracle)
  (let* ([t (checked-unary source)]
         [raw (compile-core t)]
         [plain (lower raw)]
         [interpreted (evaluate t '())]
         [residual ((run raw) '())]
         [fast (eval plain)] [lazy (eval (lower-demand raw))])
    (assert (equal? raw (mix evaluator t)))
    (assert (equal? raw (compile-again t)))
    (for-each
     (lambda (n)
       (assert (= (oracle n) (apply-fn interpreted n)
                  (apply-fn residual n) (run-nat fast n) (run-nat lazy n))))
     inputs)
    (list t raw plain)))

(define tests
  (map (lambda (item)
         (let* ([name (car item)]
                [ns (append '(0 1 2 3 7 11 31 64 257 1024 4096)
                            (if (memq name '(poly shadow)) (list (expt 2 80)) '()))]
                [data (check-program (cadr item) ns (lambda (n) (reference name n)))])
           (save (format "~a.raw.scm" name) (one-input (cadr data)))
           (save (format "~a.scm" name) (caddr data))
           (list name (car data) (map (lambda (n) (list n (reference name n))) ns))))
       examples))
(save "cases.scm" tests)
(define indexed-fast (compile-nat (cadr (assq 'indexed examples))))
(assert (equal? indexed-fast '(lambda (v0) (let ([v1 v0]) (+ v0 v1)))))
(assert (= ((eval indexed-fast) (expt 2 80)) (expt 2 81)))
(save "indexed-fast.scm" indexed-fast)

;; A step reading its tail needs the prefix. A fold with unknown count
;; also needs the zero case. Neither may turn into a last-step projection.
(define (keep-fold term oracle)
  (let* ([data (check-program term '(0 1 11 100) oracle)])
    (assert (equal? (lower-demand (cadr data)) (caddr data)))))
(keep-fold
 '(lam n Nat
    (head (rec (lam i Nat (Vec Nat (suc i))) (push 7 (nil Nat))
               (lam i Nat (lam a (Vec Nat (suc i)) (push (suc (head a)) a)))
               (suc n))))
 (lambda (n) (+ 8 n)))
(keep-fold
 '(lam n Nat
    (head (rec (lam i Nat (Vec Nat 1)) (push 7 (nil Nat))
               (lam i Nat (lam a (Vec Nat 1) (push i (nil Nat)))) n)))
 (lambda (n) (if (= n 0) 7 (- n 1))))
(write-terms examples)
(call-with-output-file "out/mini-antt/answers.tsv"
  (lambda (p)
    (for-each (lambda (item)
                (for-each (lambda (row)
                            (fprintf p "~a\t~d\t~d~%" (car item) (car row) (cadr row)))
                          (caddr item)))
              tests))
  'replace)

;; A small generated family varies nested scopes, iteration counts and
;; dynamic modulus (including zero). Division by zero follows native Nat.
(do ([k 0 (+ 1 k)]) [(= k 32)]
  (check-program
   `(lam x Nat (app (lam bias Nat
                      (rec (lam i Nat Nat) bias
                        (lam i Nat (lam a Nat (% (+ a (+ bias i)) x))) ,k))
                    (+ ,k x)))
   '(0 1 3 19 64 1024 18446744073709551616)
   (lambda (x)
     (let loop ([i 0] [a (+ k x)])
       (let ([next (+ a k x i)])
         (if (= i k) a (loop (+ 1 i) (if (zero? x) next (modulo next x)))))))))
(display "PASS Mini-AnTT conversion, refusals, six programs and 32 generated variants\n")
