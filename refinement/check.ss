;; Fresh process. Only here do programs meet their names and references.
(load "experiments.ss")
(load "challenges/manifest.ss")
(load "challenges/common.ss")
(load "challenges/inputs.ss")
(load "challenges/oracle.ss")
(load "challenges/tiers/corpus.ss")
(load "challenges/tiers/answers.ss")
(load "challenges/tiers/report.ss")
(load "refinement/examples.ss")
(load "refinement/self.ss")
(define (read-many file)
  (call-with-input-file file
    (lambda (p)
      (let loop ([xs '()])
        (let ([e (read p)]) (if (eof-object? e) (reverse xs) (loop (cons e xs))))))))
;; Parallel Scheme lets introduce fresh names. Canonicalize just these
;; names on export so two independent runs produce comparable archives.
(define (canonical term)
  (define names '())
  (define (walk t)
    (cond [(gensym? t)
           (unless (assq t names)
             (set! names (cons (cons t (gensym (symbol->string t)
                                         (format "refinement-~d" (length names)))) names)))
           (cdr (assq t names))]
          [(pair? t) (let ([a (walk (car t))]) (cons a (walk (cdr t))))]
          [(vector? t) (list->vector (walk (vector->list t)))]
          [else t]))
  (walk term))
(define before (read-many "challenges/tiers/before-refinement.scm"))
(define after (read-many "challenges/tiers/before-event-history.scm"))
(define opened
  (filter (lambda (t) (eq? 'declined (list-ref (assq (task-name t) before) 11))) all-tasks))
(define sources (map task-source opened))
(assert (equal? sources (read-many "out/refinement/sources.scm")))
(define trials (map canonical (read-many "out/refinement/plans.scm")))
(assert (= 14 (length opened)))
(assert (equal? (map car trials) (iota 14)))
(call-with-output-file "out/refinement/verified.scm"
  (lambda (p) (for-each (lambda (a) (pretty-print a p)) trials)) 'replace)
(assert (equal? trials (read-many "out/refinement/verified.scm")))
(define (jobs p) (rf-field (vector-ref p 2) 'jobs))
(define results '())
(define checked 0)
(define (exercise p xs)
  (let* ([defs (vector-ref p 1)] [code (vector-ref p 3)] [original (struct-original defs)])
    (for-each
      (lambda (x)
        (let ([want (reference-eval defs #f (list x))])
          (assert (equal? want (rf-execute original x)))
          (assert (equal? want (rf-execute code x)))
          (set! checked (add1 checked)))) xs)))
(define (change job k val)
  (map (lambda (entry) (if (eq? (car entry) k) (list k val) entry)) job))
;; Cache every call, even ones which never reached a repeated state.
;; Use every parameter for both the address and the equality guard.
(define (all-calls eqs sites)
  (filter values
    (map (lambda (d)
           (let* ([id (car d)] [all (iota (length (cadr d)))]
                  [calls (filter (lambda (s) (= (cadr s) id)) sites)])
             (and (pair? calls)
                  (list (list 'function id) (list 'sites (map car calls))
                        (list 'guard all) (list 'key all))))) eqs)))
(define (controls p t row)
  (let* ([source (rf-source (vector-ref p 1))] [eqs (car source)] [js (jobs p)]
         [args (tier-args t (task-n t) 0)] [want (reference-eval (vector-ref p 1) #f args)])
    (define (cost new-jobs)
      (let ([v (challenge-work (rf-code eqs new-jobs) args)])
        (assert (equal? (car v) want))
        (cadr v)))
    (let ([chosen (cost js)])
      (assert (= chosen (list-ref row 8)))
      (list (task-name t) (cost '()) (cost (all-calls eqs (cadr source)))
            (cost (map (lambda (j) (change j 'key '())) js))
            (cost (map (lambda (j) (change j 'key (rf-field j 'guard))) js)) chosen))))
(define small-inputs (tiny-words '(-1 0 2 3/2) 3))
(define replays
  (map
    (lambda (t trial)
      (let* ([src (task-source t)] [name (task-name t)] [row (assq name after)]
             [raw (drive-search src rf-raw #f)] [fast (drive-search src optimized-key #f)])
        (assert (equal? (canonical (car raw)) (cdr trial)))
        (assert (equal? (canonical (car fast)) (cdr trial)))
        (assert (equal? (caddr raw) (caddr fast)))
        (cond
          [(eq? 'declined (cadr trial))
           (assert (eq? 'declined (list-ref row 11)))
           (assert (not (derive-try (lambda () (discover src)))))]
          [else
           (let ([p (caddr trial)])
             (assert (eq? (list-ref row 10) 'refinement))
             (assert (equal? p (canonical (discover src))))
             (assert (equal? (plan-program p) (vector-ref p 3)))
             (for-each
               (lambda (k)
                 (let ([bad (vector-copy p)])
                   (vector-set! bad k (if (= k 2) '() '(lambda (x) 0)))
                   (assert (guard (e [(and (who-condition? e) (eq? 'plan-program (condition-who e))) #t])
                             (plan-program bad) #f)))) '(2 3))
             (exercise p small-inputs)
             (set! results (cons (controls p t row) results)))])
        (list name (length (caddr raw)) (cadr raw) (cadr fast)
              (apply max 0 (map (lambda (q) (quotient (length q) 2)) (caddr raw))))))
    opened trials))
(set! results (map (lambda (t) (assq (task-name t) results))
                   (filter (lambda (t) (assq (task-name t) results)) opened)))
(assert (= (length results) 6))
(define (sums col) (apply + (map (lambda (x) (list-ref x col)) replays)))
(printf "14 searches ~s~%Indexed/all calls/empty/full/chosen ~s~%" replays results)

;; Probe agreement is not a proof. Remove the equality guard only in
;; this negative control and exhibit an actual incorrect answer.
(define hidden (discover-refinement rf-hidden))
(define split-job (car (jobs hidden)))
(assert (equal? (rf-field split-job 'key) '(0 1)))
(assert (equal? (rf-field split-job 'guard) '(0 1 2)))
(define unguarded
  (rf-code (car (rf-source (vector-ref hidden 1)))
           (list (change split-job 'guard (rf-field split-job 'key)))))
(define adversaries (tiny-words '(0 99) 4))
(exercise hidden adversaries)
(define witness
  (exists (lambda (x)
            (let ([want (rf-execute (vector-ref hidden 3) x)] [got (rf-execute unguarded x)])
              (and (not (equal? want got)) (list x want got)))) adversaries))
(assert witness)
(define noise (discover-refinement rf-noise))
(assert (equal? (rf-field (vector-ref noise 2) 'dependencies) '((0 1) (0))))
(exercise noise small-inputs)
;; Force a collision in radix * position + score, including across
;; different depths. The full equality check must reject the hit.
(define collide
  '(begin
     (define (branch xs n)
       (if (null? xs) n
           (+ (branch (cdr xs) n) (branch (cdr xs) (+ n (car xs))))))
     (define (sum xs) (branch xs 0))))
(define colliding (discover-refinement collide))
(assert (equal? (rf-field (car (jobs colliding)) 'key) '(0 1)))
(exercise colliding (tiny-words '(0 1000003 -1000003) 4))
(printf "Additional differential checks ~s, guard witness ~s~%" checked witness)
(load "refinement/audit.ss")
