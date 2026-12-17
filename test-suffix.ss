(load "experiments.ss")
(define tests 0)
(define (check! x y where)
  (unless (equal? x y) (error 'suffix "mismatch" where x y))
  (set! tests (+ tests 1)))
(define (words vals n)
  (if (zero? n) '(())
      (let ([prev (words vals (- n 1))])
        (cons '() (apply append (map (lambda (v) (map (lambda (t) (cons v t)) prev)) vals))))))
(define (compare src kind cases)
  (let* ([p (discover src)] [code (plan-program p)] [ref (structural-original p)])
    (check! (vector-ref p 0) kind src)
    (check! (free (core code)) '() 'closed)
    (for-each (lambda (xs)
                (check! (guest-result (guest-call code xs)) (guest-result (guest-call ref xs))
                        (list (plan-report p) xs))) cases)))
(define samples
  (append (words '(0 -1 1/2 1 2) 3)
          '((3 4 6) (14 -1) (1/2 25/2) (0 0 0 0) (0 4294967296 -4294967296)
            (9999999999999999999999999 13) (4 3 1 2 3 6 3) (10 10 -7))))
(for-each
 (lambda (src) (compare src 'threshold samples))
 (list (read-one "challenges/inversions.scm")
   '(begin
      (define (gain xs k)
        (if (null? xs) 0
            (+ (gain (cdr xs) k) (if (< k (* 2 (car xs))) (car xs) 0))))
      (define (total xs) (if (null? xs) 0 (+ (total (cdr xs)) (gain (cdr xs) (car xs))))))
   '(begin
      (define (copies xs k)
        (if (null? xs) 0 (+ (if (= k (car xs)) 1 0) (copies (cdr xs) k))))
      (define (total xs) (if (null? xs) 0 (+ (total (cdr xs)) (copies (cdr xs) (car xs))))))
   '(begin
      (define (grow xs lower)
        (if (null? xs) 0
            (let ((x (car xs)) (tail (cdr xs)))
              (if (< lower x) (max (grow tail lower) (+ 1 (grow tail x))) (grow tail lower)))))
      (define (longer xs) (grow xs 0)))
   '(begin
      (define (pick xs last)
        (if (null? xs) 0
            (max (pick (cdr xs) last)
                 (if (< (car xs) last) (+ (car xs) (pick (cdr xs) (car xs))) 0))))
      (define (score xs) (pick xs 10)))))
(for-each
 (lambda (src) (compare src 'translations samples))
 (list (read-one "challenges/subset.scm")
   '(begin
      (define (signs xs k)
        (if (null? xs) (= k -2)
            (or (signs (cdr xs) (+ k (car xs))) (signs (cdr xs) (- k (car xs))))))
      (define (test xs) (signs xs -3)))
   '(begin
      (define (ways xs r)
        (if (null? xs) (if (= 0 r) 1 0)
            (+ (ways (cdr xs) r) (ways (cdr xs) (- r (car xs))))))
      (define (count xs) (ways xs 2)))
   '(begin
      (define (choose xs t)
        (if (null? xs) (= t 0)
            (or (choose (cdr xs) t) (choose (cdr xs) (- t (car xs)))
                (choose (cdr xs) (- t (* 2 (car xs)))))))
      (define (possible xs) (choose xs 4)))))
(define match-source
  '(define (fits a b)
     (cond ((null? a) #t) ((null? b) #f)
           (else (or (and (= (car a) (car b)) (fits (cdr a) (cdr b))) (fits a (cdr b)))))))
(define plan (discover match-source))
(define native (compile-grid plan))
(define inputs (words '(0 1) 3))
(for-each
  (lambda (a)
    (for-each
      (lambda (b)
        (let ([ref (guest-result (guest-call (structural-original plan) a b))])
          (check! (guest-result (guest-call (plan-program plan) a b)) ref 'bool-grid)
          (check! (native (list->vector a) (list->vector b)) ref 'native-bool-grid))) inputs)) inputs)
;; A formerly unsupported query-dependent weight. The old scalar
;; threshold pass must still refuse it. The new coefficient view can
;; represent it as k times a count, including on fractional keys.
(define weighted-request
  '(begin (define (g xs k)
            (if (null? xs) 0 (+ (g (cdr xs) k) (if (< (car xs) k) k 0))))
          (define (f xs) (if (null? xs) 0 (g (cdr xs) (car xs))))))
(check! (derive-try (lambda () (discover-before-derived weighted-request))) #f 'old-range)
(compare weighted-request 'indexed-view samples)
;; Deliberately invalidate the structural assumptions in each rule.
(for-each
  (lambda (src)
    (check! (guard (ex [(discovery-miss? ex) 'unsupported]) (discover src) 'compiled) 'unsupported src))
  '((begin (define (g xs k) (if (null? xs) (= k 0) (or (g xs k) (g (cdr xs) (- k (car xs))))))
           (define (f xs) (g xs 2)))
    (define (bad xs ys) (if (null? xs) #t (if (null? ys) 0 (bad (cdr xs) (cdr ys)))))))
;; Test both orientations, ties, and aggregate maintenance after rotations.
(let loop ([t #f] [xs '()] [i 0])
  (when (< i 165)
    (let* ([k (- (modulo (* i 37) 101) 50)] [w (- (modulo i 9) 4)]
           [next (avl-put t k (+ w (avl-get t k)))]
           [rows (cons (cons k (+ w (avl-get t k))) (remp (lambda (kv) (= (car kv) k)) xs))])
      (for-each
        (lambda (q)
          (for-each (lambda (below?)
                      (let ([vs (map cdr (filter (lambda (kv) ((if below? < >) (car kv) q)) rows))])
                        (check! (avl-range next q below? + avl-sum) (apply + vs) 'range-sum)
                        (check! (avl-range next q below? max avl-peak) (apply max 0 vs) 'range-max)))
                    '(#t #f))) '(-51 -3 -1/2 0 17 51))
      (loop next rows (+ 1 i)))))
(printf "~a range, support, rejection and Boolean grid checks passed.~%" tests)

;; Exercise the second round of rules on additional programs and on
;; counterexamples for the proof obligations, including a signed cost
;; that must take the budget fallback.
(define (arena-source group name)
  (list-ref (assq name (read-one (format "challenges/arena/~a.scm" group))) 4))
(define signed-samples (words '(-1 0 2) 4))
(compare (arena-source 'beyond 'three-sum) 'membership signed-samples)
(compare (arena-source 'beyond 'zero-sum-slices) 'moving-index signed-samples)
(compare (arena-source 'sums 'min-partition-gap) 'translations samples)
(compare (arena-source 'sums 'bounded-knapsack) 'budget
         (append '((1/2 3/2 15 4) (16 18 -4 7) (0 0) (20) (21)) signed-samples))
(compare
 '(begin (define (best xs left)
           (if (null? xs) 0
               (if (< (* 2 (car xs)) left)
                   (max (best (cdr xs) left) (+ 1 (best (cdr xs) (- left (* 2 (car xs))))))
                   (best (cdr xs) left))))
         (define (take xs) (best xs 4)))
 'budget samples)
(compare
 '(begin (define (score xs n)
           (if (null? xs) (* n n)
               (max (score (cdr xs) (- n (car xs))) (score (cdr xs) (+ n (car xs))))))
         (define (gain xs) (score xs 3)))
 'translations signed-samples)
(compare
 '(begin (define (prefix xs n)
           (if (null? xs) 0
               (+ (if (= n 2) (car xs) 0) (prefix (cdr xs) (- n (car xs))))))
         (define (scan xs)
           (if (null? xs) 0 (+ (scan (cdr xs)) (prefix xs 1)))))
 'moving-index signed-samples)

;; Put the recursive call first. Chez can distinguish the operand order
;; of min and max when the arguments tie at signed zero.
(let ([cases (append signed-samples
                     '((-1 -0.0) (-1 -0.0 -1 0) (-1 0 -1 -0.0)
                       (2 5 1 3) (3 2 1) (1 3 1 3) (-3 -2 -1)))])
  (for-each
    (lambda (op empty)
      (compare
        `(begin
           (define (seek xs k)
             (if (null? xs) ,empty (if (< k (car xs)) (car xs) (seek (cdr xs) k))))
           (define (best xs)
             (if (null? xs) ,empty (,op (best (cdr xs)) (seek (cdr xs) (car xs))))))
        'frontier cases))
    '(+ min max) '(0 100 -100)))
(check! (guard (ex [(discovery-miss? ex) 'rejected])
          (discover-frontier
            '(begin
               (define (seek xs k)
                 (if (null? xs) 0 (if (< k (car xs)) (car xs) (seek (cdr xs) k))))
               (define (hits xs)
                 (if (null? xs) xs (cons (hits (cdr xs)) (seek (cdr xs) (car xs)))))))
          'compiled)
        'rejected 'reversed-cons)

(for-each
  (lambda (src)
    (check! (guard (ex [(discovery-miss? ex) 'rejected]) (discover src) 'compiled)
            'rejected src))
  '((begin (define (cost xs k)
             (if (null? xs) 0
                 (if (< k (car xs)) (cost (cdr xs) (- k (car xs))) (cost (cdr xs) k))))
           (define (run xs) (cost xs 4)))
    (begin (define (first xs) (car xs)) (define (bad xs) (first xs)))
    (define (bad xs) (if (and (pair? xs) (positive? (car xs))) (cadr xs) 0))
    (define (bad xs) (if (or (null? xs) (= 0 (car xs))) 0 (cadr xs)))))

;; Earlier suffix rules still decline. The general search must preserve
;; short-circuiting on signed, repeated and fractional data.
(define nonlinear-request
  '(begin (define (g xs k) (if (null? xs) (= k 0) (or (g (cdr xs) k) (g (cdr xs) (* k (car xs))))))
           (define (f xs) (g xs 3))))
(check! (derive-try (lambda () (discover-before-refinement nonlinear-request))) #f 'old-nonlinear)
(compare nonlinear-request 'refinement samples)

(define nested-request
  '(begin (define (hit xs k) (if (null? xs) #f (or (= k (car xs)) (hit (cdr xs) k))))
           (define (look xs k)
             (if (null? xs) #f (or (hit (cdr xs) k) (look (cdr xs) (+ k 1)))))
           (define (run xs) (if (null? xs) #f (or (look (cdr xs) (car xs)) (run (cdr xs)))))))
(check! (derive-try (lambda () (discover-before-refinement nested-request))) #f 'old-nested)
(compare nested-request 'refinement samples)
(printf "~a total suffix optimization checks passed.~%" tests)
