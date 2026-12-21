;; Run from the repository root with scheme --script refinement/test-address.ss
(load "experiments.ss")
(load "challenges/manifest.ss")
(load "challenges/common.ss")
(load "challenges/inputs.ss")
(load "challenges/oracle.ss")
(load "challenges/tiers/corpus.ss")
(load "challenges/tiers/answers.ss")
(load "challenges/tiers/report.ss")
(load "refinement/examples.ss")
(load "refinement/address.ss")

(define (read-many file)
  (call-with-input-file file
    (lambda (p)
      (let loop ([xs '()])
        (let ([e (read p)]) (if (eof-object? e) (reverse xs) (loop (cons e xs))))))))
(define before (read-many "challenges/tiers/before-refinement.scm"))
(define base (read-many "challenges/tiers/baseline.scm"))
(define opened
  (filter (lambda (t) (eq? 'declined (list-ref (assq (task-name t) before) 11))) all-tasks))
(define small (tiny-words '(-1 0 2 3/2) 3))
(define checked 0)
(define (measure-plan name p tests x expected)
  (define defs (vector-ref p 1))
  (define eqs (car (rf-source defs)))
  (define jobs (rf-field (vector-ref p 2) 'jobs))
  (define old (vector-ref p 3))
  (define facts (addr-facts eqs))
  (define projected (addr-project jobs facts))
  (define new (addr-code eqs jobs projected))
  ;; Controls use the unmodified emitter and preserve procedure tags.
  (define (control fields)
    (rf-code eqs (map (lambda (j keep)
                        (cons (list 'guard keep) (remq (assq 'guard j) j))) jobs fields)))
  (define cancel
    (control (map (lambda (j)
                    (let ([key (rf-field j 'key)] [live (rf-field j 'guard)])
                      (if (null? key) live (remv (car key) live)))) jobs)))
  (define equalities (control (map caddr projected)))
  (define (check! input)
    (let ([v (if (eq? name 'selector)
                 (rf-execute rf-raw input)
                 (reference-eval defs #f (list input)))])
      (assert (equal? v (rf-execute old input)))
      (assert (equal? v (rf-execute new input)))
      (set! checked (add1 checked))))
  (for-each check! tests)
  (let* ([baseline (challenge-work old (list x))]
         [single (challenge-work cancel (list x))]
         [eqs-only (challenge-work equalities (list x))]
         [opt (challenge-work new (list x))])
    (for-each (lambda (ans) (assert (equal? (car ans) (car baseline)))) (list single eqs-only opt))
    (when expected
      (assert (= expected (cadr baseline)))
      (assert (equal? (car baseline) (reference-eval defs #f (list x)))))
    (printf "~a ~a ~a ~a ~a ~s~%" name (cadr baseline) (cadr single) (cadr eqs-only) (cadr opt) projected)
    projected))
(define accepted 0)
(for-each
  (lambda (t)
    (let ([p (derive-try (lambda () (discover-refinement (task-source t))))])
      (when p
        (set! accepted (add1 accepted))
        (measure-plan (task-name t) p small (car (tier-args t (task-n t) 0))
                      (list-ref (assq (task-name t) base) 8)))))
  opened)
(assert (= 14 (length opened)))
(assert (= 6 accepted))
(define (extra name src tests x)
  (measure-plan name (discover-refinement src) tests x #f))
(assert (equal? (extra 'wide (rf-wide 5) small (iota 10)) '((0 #f (1)))))
(assert (equal? (extra 'hidden rf-hidden (tiny-words '(0 99) 4) '(0 99 0 0 99 99 99 0))
                '((0 #f (1 2)))))
(extra 'collision
  '(begin
     (define (branch xs n)
       (if (null? xs) n
           (+ (branch (cdr xs) n) (branch (cdr xs) (+ n (car xs))))))
     (define (sum xs) (branch xs 0)))
  (tiny-words '(0 1000003 -1000003) 4) '(0 1000003 0 -1000003))
;; Two procedures share a table. Numeric fields from array reads can
;; equal fractions of a unit, defeating separation by procedure number.
(define mixed
  '(begin
     (define (left n xs)
       (if (null? xs) n
           (+ (left n (cdr xs)) (left (+ n (car xs)) (cdr xs)))))
     (define (right n xs)
       (if (null? xs) (+ n 10)
           (+ (right n (cdr xs)) (right (+ n (car xs)) (cdr xs)))))
     (define (total xs) (+ (left 0 xs) (right 0 xs)))))
(define mixed-plan (discover-refinement mixed))
(define mixed-projection
  (measure-plan 'mixed mixed-plan (tiny-words '(0 1/3000009 -1/3000009) 4) '(1/3000009 1/3000009 0) #f))
(assert (for-all cadr mixed-projection))
(define unsafe
  (addr-code (car (rf-source (vector-ref mixed-plan 1)))
             (rf-field (vector-ref mixed-plan 2) 'jobs)
             (map (lambda (p) (list (car p) #f (caddr p))) mixed-projection)))
(define collision-input '(1/3000009 0))
(printf "Untagged control ~s ~s~%" (rf-execute (vector-ref mixed-plan 3) collision-input)
        (rf-execute unsafe collision-input))
(assert (not (= (rf-execute (vector-ref mixed-plan 3) collision-input)
                (rf-execute unsafe collision-input))))
(define qs (map (lambda (n)
                  (rf-columns (iota n) (map list (iota n)))) '(1 2 3 4 5 6)))
(extra 'selector rf-kernel qs (rf-columns (iota 8) '((0 1) (2 3) (4 5) (6 7))))
(printf "Differential cases: ~d~%" checked)
