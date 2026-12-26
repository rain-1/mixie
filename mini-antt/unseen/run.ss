(load "mini-antt/compiler.ss")
(load "mini-antt/timing.ss")
(load "mini-antt/corpus/cases.ss")
(load "mini-antt/unseen/cases.ss")

(define inputs '(0 1 2 5 13 32 64))
(define families '(lists nested composition evaluator))
(define bench?
  (case (length (cdr (command-line)))
    [(0) #f]
    [(1) (if (equal? (cadr (command-line)) "--bench") #t
             (error 'unseen "expected --bench" (command-line)))]
    [else (error 'unseen "expected at most one argument" (command-line))]))

(define (valid-id? id)
  (and (symbol? id)
       (let ([chars (string->list (symbol->string id))])
         (and (pair? chars)
              (for-all (lambda (c) (or (char<=? #\a c #\z)
                                       (char<=? #\0 c #\9) (char=? c #\-)))
                       chars)))))

(define (checked-cases)
  (unless (and (list? unseen-cases) (= (length unseen-cases) 16))
    (error 'unseen "expected 16 cases"))
  (for-each
   (lambda (row)
     (unless (and (list? row) (= (length row) 5) (valid-id? (car row))
                  (memq (cadr row) families) (equal? (cadddr row) inputs)
                  (procedure? (list-ref row 4)))
       (error 'unseen "invalid case row" row)))
   unseen-cases)
  (for-each
   (lambda (family)
     (unless (= 4 (length (filter (lambda (row) (eq? (cadr row) family)) unseen-cases)))
       (error 'unseen "expected four cases in family" family)))
   families)
  (let loop ([rows unseen-cases]
             [ids (append (map car corpus-cases)
                          (map car (call-with-input-file "mini-antt/examples.scm" read)))]
             [terms (map checked-unary
                         (append (map caddr corpus-cases)
                                 (map cadr (call-with-input-file "mini-antt/examples.scm" read))))]
             [checked '()])
    (if (null? rows) (reverse checked)
        (let* ([row (car rows)] [id (car row)] [term (checked-unary (caddr row))])
          (when (memq id ids) (error 'unseen "duplicate case id" id))
          (when (member term terms) (error 'unseen "duplicate checked core" id))
          (loop (cdr rows) (cons id ids) (cons term terms)
                (cons (list id (cadr row) term (list-ref row 4)) checked))))))

;; Raw quoted forms contain data. Inspect executable operator positions only.
;; Operators outside the residual vocabulary are conservatively counted as
;; unclassified, so they cannot make a case pass the dispatch audit.
(define (raw-audit code)
  (let ([dispatch 0] [helpers 0] [unknown 0])
    (let walk ([form code])
      (when (and (pair? form) (not (eq? (car form) 'quote)))
        (case (car form)
          [(evaluate walk cond case if eq? number?) (set! dispatch (+ dispatch 1))]
          [(list-ref make-pi make-fn apply-fn successor nat-op nat-elim
                     list vector-head list-fold) (set! helpers (+ helpers 1))]
          [else (set! unknown (+ unknown 1))])
        (for-each walk (cdr form))))
    (list dispatch helpers unknown)))

(define (size datum)
  (if (pair? datum) (+ 1 (size (car datum)) (size (cdr datum))) 1))

(define failures 0)
(define (check-case answers issues samples builds row)
  (let ([id (car row)] [family (cadr row)] [term (caddr row)] [oracle (cadddr row)])
    (define (record n mode expected actual)
      (set! failures (+ failures 1))
      (fprintf issues "~a\t~a\t~a\t~s\t~s~%" id n mode expected actual)
      (fprintf (current-error-port) "~a at ~a (~a): expected ~s, got ~s~%"
               id n mode expected actual))
    (define (attempt n mode thunk)
      (guard (condition [else (record n mode 'success
                                      (call-with-string-output-port
                                       (lambda (p) (display-condition condition p))))
                              #f])
        (thunk)))
    (let* ([before failures]
           [start (cpu)] [raw (attempt 'build 'mix (lambda () (compile-core term)))]
           [mix-ns (- (cpu) start)]
           [start (cpu)] [residual (and raw (attempt 'build 'run (lambda () ((run raw) '()))))]
           [run-ns (- (cpu) start)]
           [start (cpu)] [interp (attempt 'build 'interp (lambda () (evaluate term '())))]
           [interp-ns (- (cpu) start)]
           [start (cpu)] [lowered (and raw (attempt 'build 'lower (lambda () (lower raw))))]
           [lower-ns (- (cpu) start)]
           [start (cpu)] [lower-fn (and lowered (attempt 'build 'lower-eval (lambda () (eval lowered))))]
           [lower-eval-ns (- (cpu) start)]
           [start (cpu)] [demand (and raw (attempt 'build 'demand (lambda () (lower-demand raw))))]
           [demand-ns (- (cpu) start)]
           [start (cpu)] [demand-fn (and demand (attempt 'build 'demand-eval (lambda () (eval demand))))]
           [demand-eval-ns (- (cpu) start)]
           [modes (list (cons 'oracle oracle)
                        (cons 'interp (and interp (lambda (n) (apply-fn interp n))))
                        (cons 'mix (and residual (lambda (n) (apply-fn residual n))))
                        (cons 'lower lower-fn)
                        (cons 'demand demand-fn))]
           [endpoint #f])
      (for-each
       (lambda (n)
         (let ([expected (attempt n 'oracle (lambda () (oracle n)))])
           (unless (and (integer? expected) (exact? expected) (>= expected 0))
             (record n 'oracle 'natural expected))
           (for-each
            (lambda (mode)
              (when (cdr mode)
                (let ([actual (attempt n (car mode) (lambda () ((cdr mode) n)))])
                  (unless (equal? expected actual)
                    (record n (car mode) expected actual))
                  (when (and (eq? (car mode) 'mix) (integer? actual)
                             (exact? actual) (>= actual 0))
                    (fprintf answers "~a\t~d\t~d~%" id n actual)))))
            (cdr modes))
           (when (= n 64) (set! endpoint expected))))
       inputs)
      (when (and raw lowered demand)
        (let ([audit (raw-audit raw)])
          (apply fprintf builds
                 "~a\t~a\t~d\t~d\t~d\t~d\t~d\t~d\t~d\t~d\t~d\t~d\t~d\t~d\t~d\t~d~%"
                 id family (size term) (size raw) (size lowered) (size demand)
                 (append audit (list mix-ns run-ns interp-ns lower-ns lower-eval-ns
                                     demand-ns demand-eval-ns)))))
      (when (and bench? (= before failures))
        (attempt 64 'benchmark (lambda () (measure-row samples id modes 64 endpoint)))))))

(define (output filename proc)
  ;; A correctness-only run must not replace the previous timing tables.
  (if (and (not bench?) (member filename '("" "-build")))
      (call-with-string-output-port proc)
      (call-with-output-file (string-append "out/mini-antt/unseen" filename ".tsv") proc 'replace)))
(output "-answers"
  (lambda (answers)
    (output "-failures"
      (lambda (issues)
        (fprintf issues "name\tn\tmode\texpected\tactual~%")
        (output "-build"
          (lambda (builds)
            (fprintf builds "name\tfamily\tcore_nodes\traw_nodes\tlower_nodes\tdemand_nodes\tdispatch\thelpers\tunknown\tmix_ns\trun_ns\tinterp_ns\tlower_ns\tlower_eval_ns\tdemand_ns\tdemand_eval_ns~%")
            (output ""
              (lambda (samples)
                (fprintf samples "name\tn\tmode\tround\tcount\tcpu_ns\twall_ns\tvalue~%")
                (for-each (lambda (row) (check-case answers issues samples builds row))
                          (checked-cases))))))))))
(printf "~a unseen evaluation, ~d recorded failures~%" (if (zero? failures) "PASS" "FAIL") failures)
(exit (if (zero? failures) 0 1))
