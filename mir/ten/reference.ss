;; The driver supplies only names, source locations and calling conventions.
;; Evaluate the historical Scheme definitions independently of the MIR answers.
(define (load-program item)
  (let* ([name (car item)]
         [source (call-with-input-file (cadr item) read)]
         [def (if (eq? (car source) 'define)
                  source
                  (car (reverse (assq name source))))]
         [fn (eval `(let () ,def ,(caadr def)) (environment '(chezscheme)))])
    (cons name
          (if (caddr item)
              (lambda (args) (apply fn (map (lambda (n) (make-list n 1)) args)))
              fn))))
(define programs
  (map load-program (read (open-input-string (cadr (command-line))))))
(let loop ()
  (let ([request (read)])
    (unless (eof-object? request)
      (write ((cdr (assq (car request) programs)) (cdr request)))
      (newline)
      (loop))))
