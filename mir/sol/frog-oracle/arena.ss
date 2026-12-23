(import (chezscheme))

(define arena
  (call-with-input-file "challenges/arena/decisions.scm" read))
(define entry (assq 'frog-energy arena))
(unless entry (error 'frog-oracle "missing frog-energy entry"))
(define source (list-ref entry 4))
(define (compile-entry definition)
  (eval `(let () ,definition ,(caadr definition)) (environment '(chezscheme))))

;; Remove the two-step alternative from the arena definition in memory.
(define mutation-sites 0)
(define (one-step-only form)
  (cond
    [(and (list? form) (= (length form) 3)
          (eq? (car form) 'min) (eq? (cadr form) 'one))
     (set! mutation-sites (+ mutation-sites 1))
     'one]
    [(pair? form) (cons (one-step-only (car form)) (one-step-only (cdr form)))]
    [else form]))

(define frog-energy (compile-entry source))
(define mutant-source (one-step-only source))
(unless (= mutation-sites 1)
  (error 'frog-oracle "expected exactly one two-step choice" mutation-sites))
(define mutant (compile-entry mutant-source))

(let loop ()
  (let ([heights (read)])
    (unless (eof-object? heights)
      (printf "~d ~d\n" (frog-energy heights) (mutant heights))
      (loop))))
