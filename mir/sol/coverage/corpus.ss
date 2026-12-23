;; Inspect the same source records as the original tiered benchmark.
(load "experiments.ss")
(load "challenges/manifest.ss")
(load "challenges/common.ss")
(load "challenges/tiers/corpus.ss")

(define (source-path t)
  (cond [(eq? 'new (task-cohort t))
         (format "challenges/tiers/~a.scm" (task-tier t))]
        [(pilot? t) (cadr (assq (task-name t) challenges))]
        [else (format "challenges/arena/~a.scm" (task-family t))]))

(define (uses? op tree)
  (and (pair? tree)
       (or (eq? op (car tree))
           (uses? op (car tree))
           (uses? op (cdr tree)))))

(for-each
 (lambda (t)
   (printf "~a\t~a\t~a\t~a\t~a\t~a\t~a\t~a\t~a\n"
           (task-name t) (task-cohort t) (task-tier t) (task-family t)
           (task-profile t) (task-goal t) (task-n t) (source-path t)
           (if (uses? 'cons (task-source t)) 'cons 'no-cons)))
 all-tasks)

;; The archive is a sequence of datums, one per original result.
(call-with-input-file "challenges/tiers/baseline.scm"
  (lambda (port)
    (let next ([row (read port)])
      (unless (eof-object? row)
        (unless (= 14 (length row)) (error 'coverage "bad baseline row" row))
        (let ([fields (list-head row 13)])
          (display (car fields))
          (for-each (lambda (x) (printf "\t~a" x)) (cdr fields))
          (newline))
        (next (read port))))))
