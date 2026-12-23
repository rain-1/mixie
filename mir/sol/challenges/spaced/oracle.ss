(import (chezscheme))

(define arena
  (call-with-input-file "challenges/arena/decisions.scm" read))
(define entry (assq 'spaced-donations arena))
(unless entry (error 'spaced-oracle "missing spaced-donations entry"))
(define definition (list-ref entry 4))
(define collect
  (eval `(let () ,definition ,(caadr definition)) (environment '(chezscheme))))

(let loop ()
  (let ([weights (read)])
    (unless (eof-object? weights)
      (printf "~d\n" (collect weights))
      (loop))))
