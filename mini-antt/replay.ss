;; Fresh process. No lab.ss, mix.scm or type checker. The evaluator is data only.
(import (chezscheme))
(load "mini-antt/values.ss")
(load "mini-antt/lower.ss")
(define (read-output path)
  (call-with-input-file (string-append "out/mini-antt/" path) read))
(define (wrap e) `(lambda (x) (let loop ([x x]) ,e)))
(define saved (read-output "compiler.scm"))
(define compile-core (eval saved))
(define cogen (eval (read-output "generator.scm")))
(define evaluator (call-with-input-file "mini-antt/evaluator.scm" read))
(assert (equal? (wrap (cogen evaluator)) saved))
(for-each
 (lambda (test)
   (let* ([name (car test)] [raw (compile-core (cadr test))]
          [restored (read-output (format "~a.raw.scm" name))]
          [plain (read-output (format "~a.scm" name))]
          [residual ((eval restored) '())] [fast (eval plain)])
     (assert (equal? (wrap raw) restored))
     (assert (equal? plain (lower raw)))
     (when (eq? name 'indexed)
       (assert (equal? (lower-demand raw) (read-output "indexed-fast.scm"))))
     (for-each (lambda (pair)
                 (assert (= (cadr pair) (apply-fn residual (car pair)) (fast (car pair)))))
               (caddr test))))
 (read-output "cases.scm"))
(display "PASS fresh compiler regeneration, saved residuals and standalone Scheme\n")
