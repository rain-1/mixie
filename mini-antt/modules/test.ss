(load "mini-antt/modules/graph.ss")

(define (expect-build bundle names)
  (assert (equal? names (module-bundle-recompiled bundle))))

(define (diamond k d)
  `((result (left right) (lam n Nat (+ (app left n) (app right n))))
    (left (leaf) (lam n Nat (app leaf (suc n))))
    (right (leaf) (lam n Nat (* 2 (app leaf n))))
    (leaf () (lam n Nat (+ n ,k)))
    (disconnected () (lam n Nat (* n ,d)))))

(define first (build-modules (diamond 2 3) #f))
(expect-build first '(leaf left right result disconnected))
(define unchanged (build-modules (diamond 2 3) first))
(expect-build unchanged '())
(define leaf-edit (build-modules (diamond 8 3) unchanged))
(expect-build leaf-edit '(leaf left right result))
(define disconnected-edit (build-modules (diamond 8 7) leaf-edit))
(expect-build disconnected-edit '(disconnected))

(do ([n 0 (+ n 1)]) ((= n 10))
  (for-each
    (lambda (bundle k d)
      (assert (= (module-run bundle 'result n) (+ (+ n 1 k) (* 2 (+ n k)))))
      (assert (= (module-run bundle 'disconnected n) (* n d))))
    (list first unchanged leaf-edit disconnected-edit)
    '(2 2 8 8)
    '(3 3 3 7)))

(define (verify-rejection who thunk)
  (assert (guard (condition [(and (who-condition? condition)
                                  (eq? (condition-who condition) who)) #t])
            (thunk) #f)))

(for-each
  (lambda (who declarations)
    (verify-rejection who (lambda () (build-modules declarations first))))
  '(build-modules build-modules build-modules compile-module build-modules resolve)
  '(((leaf () (lam n Nat n)) (leaf () (lam n Nat n)))
    ((leaf (missing) (lam n Nat n)))
    ((leaf (right) right) (right (leaf) leaf))
    ((leaf () (lam n Nat Nat)))
    ((leaf (right right) right) (right () (lam n Nat n)))
    ((leaf () (lam n Nat (app right n))) (right () (lam n Nat n)))))
(expect-build (build-modules (diamond 2 3) first) '())

;; Reordering the imports changes their positions but preserves the
;; meaning of the client's named calls. Neither supplier needs a rebuild.
(define (ordered imports)
  `((client ,imports (lam n Nat (app left (app right n))))
    (left () (lam n Nat (suc n)))
    (right () (lam n Nat (* n 2)))))
(define linked (build-modules (ordered '(left right)) #f))
(define swapped (build-modules (ordered '(right left)) linked))
(expect-build swapped '(client))
(assert (= 11 (module-run linked 'client 5) (module-run swapped 'client 5)))

(define (module-name i) (string->symbol (string-append "m" (number->string i))))
(define names (map module-name (iota 100)))
(define (chain start)
  (reverse
    (cons `(m0 () (lam n Nat (+ n ,start)))
          (map (lambda (name dependency)
                 `(,name (,dependency) (lam n Nat (suc (app ,dependency n)))))
               (cdr names)
               (reverse (cdr (reverse names)))))))
(define initial-chain (build-modules (chain 10) #f))
(expect-build initial-chain names)
(expect-build (build-modules (chain 10) initial-chain) '())
(define edited-chain (build-modules (chain 40) initial-chain))
(expect-build edited-chain names)
(for-each
  (lambda (name offset)
    (assert (= (+ 7 10 offset) (module-run initial-chain name 7)))
    (assert (= (+ 7 40 offset) (module-run edited-chain name 7))))
  names (iota 100))

(display "module graph tests passed\n")
