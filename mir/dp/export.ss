;; Run from the repository root with the same portfolio as tiers/run.ss.
(load "experiments.ss")
(load "teaching/compiler.ss")
(load "challenges/manifest.ss")
(load "challenges/common.ss")
(load "challenges/inputs.ss")
(load "challenges/oracle.ss")
(load "challenges/tiers/corpus.ss")
(load "challenges/tiers/answers.ss")

(define library (read-one "teaching/first/library.scm"))

;; Only integer, boolean and symbolic trees cross the process boundary.
(define (json x)
  (cond [(list? x)
         (display "[")
         (unless (null? x)
           (json (car x))
           (for-each (lambda (item) (display ",") (json item)) (cdr x)))
         (display "]")]
        [(symbol? x) (write (symbol->string x))]
        [(boolean? x) (display (if x "true" "false"))]
        [(and (integer? x) (exact? x)) (write x)]
        [else (error 'dp "unsupported datum" x)]))

;; Reconstruct the frontend's neutral completion for a partial helper. The
;; original call sites must prove that the argument is nonempty.
(define (source-table src)
  (let* ([defs (rec-definitions src)]
         [direct (guard (ex [else #f]) (rec-equations defs))])
    (if direct (list 'direct direct)
        (let* ([name (caar defs)] [arg (caadar defs)]
               [guarded `(begin (define (,name ,arg)
                                  (if (null? ,arg) 0 ,(caddr (cadr src))))
                               ,(caddr src))])
          (assert (and (eq? (car src) 'begin) (= 2 (length defs)) (= 1 (length (cadar defs)))))
          (list 'guarded (rec-equations (rec-definitions guarded) name))))))

(define (samples t p)
  (define code (summary-program p))
  (define name (task-name t))
  (define defs (struct-definitions (task-source t) 1))
  (define (ref args) (reference-eval defs #f args))
  (define (checked kind args want)
    (assert (equal? want (guest-result (apply guest-call code args))))
    (list kind (car args) want))
  (define (small args)
    (let ([v (ref args)])
      (when (eq? 'new (task-cohort t)) (assert (equal? v (tier-answer t args))))
      (checked 'small args v)))
  (define (sized kind size seed)
    (let ([args (tier-args t size seed)])
      (checked kind args (if (pilot? t) (challenge-answer name size) (ref args)))))
  (append
    (map small (if (eq? 'new (task-cohort t))
                   (append (tier-samples t) (extra-samples name) (exhaustive-samples (task-profile t)))
                   (tier-samples t)))
    (list (sized 'shared (task-n t) 0))
    (apply append (map (lambda (seed) (map (lambda (n) (sized 'growth n seed)) '(32 64 128)))
                       (if (pilot? t) '(0) '(0 1))))))

(define (proposal src p cases)
  (let* ([table (source-table src)] [eqs (cadr table)])
    (assert (equal? eqs (rec-equations (vector-ref p 1))))
    (assert (eq? 's0 (summary-query p)))
    (list (car table) src (map (lambda (r) (list (car r) (cdr r))) eqs)
          (summary-basis p) (summary-empty p) (summary-updates p) cases)))

(define (export-task t)
  (define src (task-source t))
  (define p (select-with-lessons src library (lambda (p) p) (lambda (_) #f)))
  (json (list (task-name t) (task-tier t)
              (and p (recursive-plan? p) (proposal src p (samples t p)))))
  (newline))

(define (standalone path)
  (define src
    (call-with-input-file path
      (lambda (port)
        (let ([src (read port)])
          (unless (eof-object? (read port)) (error 'dp "expected one definition or begin"))
          src))))
  (define p (incrementalize src 'cons))
  (define original (recursive-batch-source (rec-definitions src)))
  (define generated (summary-program p))
  (define (check xs)
    (let ([v (guest-result (guest-call original xs))])
      (assert (equal? v (guest-result (guest-call generated xs))))
      (list 'small xs v)))
  (assert (recursive-plan? p))
  (json (proposal src p (map check (tiny-words '(-1 0 2) 3))))
  (newline))

(if (member "--file" (command-line))
    (standalone (getenv "DP_SOURCE"))
    (for-each export-task all-tasks))
