;; An observation is the position of a matching element, with absence
;; represented separately. The teacher chooses how to interpret each
;; source mode. A proof maps that mode to a rank in the matching stream.
;; The backend materializes all queries using ordinary persistent maps.
(define (event-layout test positive?)
  (define (expression? t var)
    (or (and (integer? t) (exact? t)) (eq? t var)
        (and (pair? t) (memq (car t) '(+ - * min max))
             (for-all (lambda (x) (expression? x var)) (cdr t)))))
  (require-rule (and (pair? test) (memq (car test) '(< =))) "expected one comparison")
  (let* ([swap? (expression? (cadr test) 'x)]
         [key (if swap? (caddr test) (cadr test))]
         [value (if swap? (cadr test) (caddr test))])
    (require-rule (and (expression? key 'q) (expression? value 'x)) "keys are not separable")
    ;; On integers, complementing a strict comparison shifts the cut.
    (case (car test)
      [(=) (require-rule positive? "cannot index disequality") (list 'point key value)]
      [else (list (if (eq? positive? swap?) 'below 'above)
                  (if positive? key (list (if swap? '- '+) key 1)) value)])))

(define (event-derive task registers)
  (define h (caar task))
  (define sites (cdr task))
  (define e0 (car sites))
  (define role (if (= 1 (length e0)) 'key registers))
  (define (args mode) (case role [(key) '(q)] [(clock) '(q d)] [else (list 'q mode)]))
  (define (row m)
    (let* ([a (args m)] [nil (unfold-helper h 'empty a)]
           [step (unfold-helper h 'more a)])
      (require-rule (and (shape? step 'if 3) (equal? step (unfold-helper h 'one a))) "not a uniform discriminator")
      (list nil (cadr step) (caddr step) (cadddr step))))
  (define (jump term)
    (let* ([offset (and (shape? term '+ 2)
                        (cond [(exact-real? (cadr term)) (cons (cadr term) (caddr term))]
                              [(exact-real? (caddr term)) (cons (caddr term) (cadr term))]
                              [else #f]))]
           [call (if offset (cdr offset) term)])
      (and (shape? call 'old (length e0)) (eq? (cadr call) 'q)
           (let ([v (if (= 2 (length e0)) (caddr call) #f)])
             (list (if (eq? role 'mode) v #f)
                   (if (eq? role 'clock)
                       (let ([delta (p- (as-poly v '(d)) (pvar 'd))])
                         (or (p-number delta) (refuse "non-translation clock")))
                       0)
                   (if offset (car offset) 0))))))
  (define (start)
    (and (eq? role 'mode)
         (begin
           (require-rule (and (literal? (cadr e0))
                              (for-all (lambda (a) (equal? (cadr e0) (cadr a))) sites))
                         "varying initial control")
           (cadr e0))))
  (define (numeric? e)
    (or (exact-real? e) (memq e '(d q x))
        (and (pair? e) (memq (car e) '(+ - * min max)) (for-all numeric? (cdr e)))))
  (define (key-input? e)
    (or (and (integer? e) (exact? e))
        (equal? e (list 'car (caadr (cadar task))))
        (and (pair? e) (memq (car e) '(+ - * min max)) (for-all key-input? (cdr e)))))
  (define (try positive?)
    (let loop ([m (start)] [seen '()] [config #f])
      (when (or (member m seen) (>= (length seen) 6)) (refuse "event machine does not close"))
      (let* ([r (row m)] [hit (if positive? (caddr r) (cadddr r))]
             [skip (jump (if positive? (cadddr r) (caddr r)))]
             [move (jump hit)] [layout (event-layout (cadr r) positive?)])
        (require-rule (and skip (equal? (car skip) m) (numeric? (car r))) "miss changes the query")
        (let ([info (list layout (car r) (cadr skip) (caddr skip))])
          (when config (require-rule (equal? config info) "different event alphabets"))
          (if move
              (begin (require-rule (and (literal? (car move)) (equal? (cdr skip) (cdr move)))
                                   "inconsistent jump")
                     (loop (car move) (cons m seen) info))
              (begin (require-rule (numeric? hit) "nonterminal hit")
                     (list info hit (reverse (cons m seen)) role)))))))
  (require-rule (and (memv (length e0) '(1 2))
                     (for-all (lambda (a) (and (key-input? (car a))
                                               (or (not (eq? role 'clock)) (key-input? (cadr a))))) sites))
                "event keys must be integers")
  (or (attempt-rule (lambda () (try #t))) (try #f)))

;; Symbolic prepend law for an indexed observation. Before prepend each
;; old observation is arbitrary. Compare the source transition and the
;; proposed representation separately on the true and false branches.
(define (check-event-rows model rows)
  (require-rule (= (length rows) (length (caddr model))) "missing event mode")
  (for-each
    (lambda (i row)
      (let* ([k (car row)] [next (and (< (+ i 1) (length rows)) (car (list-ref rows (+ i 1))))]
             [emit (if next (list 'old next) 'head)]
             [hold (list 'old k)])
        (require-rule (and (fixnum? k) (<= 1 k 6)) "invalid ordinal")
        (unless (equal? (cdr row) (list emit hold))
          (refuse "source transition disagrees" i (list emit hold)))
        (unless (equal? (cdr row) (list (if (= 1 k) 'head (list 'old (- k 1))) hold))
          (refuse "prepend counterexample" i k emit))))
    (iota (length rows)) rows))

(define (emit-events task model rows)
  (let* ([info (car model)] [hit (cadr model)] [layout (car info)]
         [nil (cadr info)] [step (caddr info)] [bonus (cadddr info)]
         [op (car layout)] [key (cadr layout)] [value (caddr layout)]
         [point? (eq? op 'point)]
         [store (if point? 'hash-put 'ordered-raise)]
         [initial (if point? '(empty-hash) '(empty-ordered))]
         [push `(let ((table (car state)) (history (cdr state)) (rank (+ 1 (array-length history))))
                  (cons (,store table ,value rank) (array-push history (cons x table))))])
    (define (finish value distance)
      (let ([delta (if (zero? step) 's1 (term+ 's1 (term* step distance)))])
        (term+ (term* bonus distance) (tsub value (list (cons 'd delta))))))
    (define (probe table)
      (if point? (list 'hash-get table key 0)
          (list (if (eq? op 'above) 'peak-above 'peak-below) table key)))
    (define (select program table)
      `(let ((r ,(probe table)))
         (if (= r 0) ,(finish nil 'size)
             (let ((node (array-ref history (- r 1))))
               ,(if (eq? (cadar program) 'head)
                    `(let ((x (car node))) ,(finish hit '(- size r)))
                    (select (cdr program) '(cdr node)))))))
    ;; A single checked row stops at the first hit. If its answer ignores
    ;; the item, the only remaining use of history is its length.
    (if (and (null? (cdr rows)) (not (has-name? 'x hit)))
        (emit-client task `(cons ,initial 0)
          `(let ((rank (+ 1 (cdr state))))
             (cons (,store (car state) ,value rank) rank))
          `(let ((q s0) (size (cdr state)) (r ,(probe '(car state))))
             (if (= r 0) ,(finish nil 'size) ,(finish hit '(- size r)))))
        (emit-client task `(cons ,initial (make-array 0 0)) push
          `(let ((q s0) (history (cdr state)) (size (array-length history)))
             ,(select rows '(car state)))))))
(define (instantiate-events task lesson)
  (let ([rows (cdr lesson)])
    (require-rule (and (pair? rows) (<= (length rows) 6)) "bad event program")
    (or (exists (lambda (role)
                  (attempt-rule
                    (lambda ()
                      (let ([model (event-derive task role)])
                        (check-event-rows model rows)
                        (emit-events task model rows))))) '(mode clock))
        (refuse "no event simulation"))))
