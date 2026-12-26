;; Run from the repository root with a file containing one Mini-AnTT term.
(load "mini-antt/compiler.ss")
(unless (>= (length (command-line)) 2)
  (error 'mini "usage: --script mini-antt/run.ss TERM.scm [natural ...]"))
(define code (compile-nat (read-one (cadr (command-line)))))
(define program (eval code))
(pretty-print code)
(for-each
  (lambda (text) (printf "~a -> ~d~%" text (run-nat program (string->number text))))
  (cddr (command-line)))
