(load "mini-antt/compiler.ss")

(define (read-single path)
  (call-with-input-file path
    (lambda (port)
      (let ([datum (read port)])
        (when (or (eof-object? datum) (not (eof-object? (read port))))
          (error 'worker "expected exactly one datum" path))
        datum))))

(define (cpu-ns)
  (let ([now (current-time 'time-process)])
    (+ (* 1000000000 (time-second now)) (time-nanosecond now))))

(define (natural? value)
  (and (integer? value) (exact? value) (>= value 0)))

(define (surface-signature domain)
  (case domain
    [(nat) '(pi input Nat Nat)]
    [(list) '(pi input (List Nat) Nat)]
    [else (error 'worker "unknown module domain" domain)]))

(define (core-signature domain)
  (resolve (surface-signature domain) '()))

;; Match the residual forms of evaluator.scm against the corresponding
;; checked core terms. In particular, x is the only residual variable.
(define (residual-matches? core residual)
  (define (form? opcode predicates datum)
    (and (pair? datum) (eq? opcode (car datum))
         (let loop ([predicates predicates] [args (cdr datum)])
           (if (null? predicates)
               (null? args)
               (and (pair? args) ((car predicates) (car args))
                    (loop (cdr predicates) (cdr args)))))))
  (define (literal value)
    (lambda (datum) (equal? value datum)))
  (define (quoted value)
    (lambda (datum) (form? 'quote (list (literal value)) datum)))
  (define (children)
    (map (lambda (term)
           (lambda (datum) (residual-matches? term datum)))
         (cdr core)))
  (cond
    [(or (number? core) (eq? core 'Nat) (eq? (car core) 'U))
     ((quoted core) residual)]
    [else
     (case (car core)
       [(var) (form? 'list-ref (list (literal 'x) (quoted (cadr core))) residual)]
       [(pi lam)
        (form? (if (eq? (car core) 'pi) 'make-pi 'make-fn)
               (cons (literal 'x) (children)) residual)]
       [(+ * %)
        (form? 'nat-op (cons (quoted (car core)) (children)) residual)]
       [(Vec nil push List empty cons)
        (form? 'list (cons (quoted (car core)) (children)) residual)]
       [(app suc rec head fold)
        (form? (cdr (assq (car core) '((app . apply-fn) (suc . successor)
                                      (rec . nat-elim) (head . vector-head)
                                      (fold . list-fold))))
               (children) residual)]
       [else #f])]))

(define directory (cadr (command-line)))
(define (output-path file)
  (string-append directory "/" file))

(define modules (make-eq-hashtable))
(define domains (make-eq-hashtable))

(define (build-module declaration stats)
  (let* ([name (car declaration)]
         [domain (cadr declaration)]
         [imports (caddr declaration)]
         [file-prefix (symbol->string name)]
         [cache-path (output-path (string-append file-prefix ".in"))]
         [check-start (cpu-ns)]
         [term (read-single (output-path (string-append file-prefix ".source")))]
         [wrapped
          (fold-right (lambda (dependency body)
                        (list 'lam dependency
                              (surface-signature (hashtable-ref domains dependency #f))
                              body))
                      term imports)]
         [signature
          (fold-right (lambda (dependency result)
                        (list 'pi
                              (core-signature (hashtable-ref domains dependency #f))
                              result))
                      (core-signature domain) imports)])
    (let-values ([(core type) (elaborate wrapped)])
      (unless (equal? type signature)
        (error 'worker "module signature mismatch" name type signature))
      (let* ([check-ns (- (cpu-ns) check-start)]
             [validate-start (cpu-ns)]
             [cached? (file-exists? cache-path)]
             [candidate (and cached?
                             (guard (condition [else #f])
                               (let ([datum (read-single cache-path)])
                                 (and (residual-matches? core datum) datum))))]
             [validate-ns (- (cpu-ns) validate-start)]
             [mode (cond [candidate 'hit] [cached? 'rejected] [else 'miss])]
             [compile-start (cpu-ns)]
             [residual (or candidate (compile-core core))]
             [compile-ns (if candidate 0 (- (cpu-ns) compile-start))]
             [link-start (cpu-ns)]
             [linked (fold-left
                       (lambda (code dependency)
                         (apply-fn code (hashtable-ref modules dependency #f)))
                       ((run residual) '()) imports)]
             [link-ns (- (cpu-ns) link-start)])
        (hashtable-set! modules name linked)
        (hashtable-set! domains name domain)
        (call-with-output-file (output-path (string-append file-prefix ".out"))
          (lambda (port) (write residual port) (newline port)))
        (fprintf stats "~a\t~a\t~a\t~a\t~a\t~a\n"
                 name mode check-ns validate-ns compile-ns link-ns)))))

(define (answer query port)
  (let* ([name (car query)]
         [input (cadr query)]
         [domain (hashtable-ref domains name #f)]
         [argument
          (case domain
            [(nat)
             (unless (natural? input) (error 'worker "expected a natural" input))
             input]
            [(list)
             (unless (and (list? input) (for-all natural? input))
               (error 'worker "expected a list of naturals" input))
             (fold-right (lambda (head tail) (list 'cons head tail))
                         '(empty Nat) input)]
            [else (error 'worker "unknown queried module" name)])]
         [result (apply-fn (hashtable-ref modules name #f) argument)])
    (unless (natural? result) (error 'worker "expected a natural result" name result))
    (fprintf port "~a\n" result)))

(call-with-output-file (output-path "stats.tsv")
  (lambda (port)
    (for-each (lambda (declaration) (build-module declaration port))
              (read-single (output-path "plan.scm")))))

(call-with-output-file (output-path "answers.txt")
  (lambda (port)
    (for-each (lambda (query) (answer query port))
              (read-single (output-path "queries.scm")))))
