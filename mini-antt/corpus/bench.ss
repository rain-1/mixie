;; These are public examples. Include a formula baseline, even where it
;; does strictly less work than the program (e.g. replacing a loop by n²).
(load "mini-antt/compiler.ss")
(load "mini-antt/timing.ss")
(load "mini-antt/corpus/cases.ss")

(define (time-case p row)
  (let* ([name (car row)] [t (checked-unary (caddr row))]
         [oracle (list-ref row 4)] [n 64]
         [raw (compile-core t)] [interpreted (evaluate t '())]
         [residual ((run raw) '())])
    (assert (memv n (cadddr row)))
    (measure-row p name
      (list (cons 'interp (lambda (k) (apply-fn interpreted k)))
            (cons 'mix (lambda (k) (apply-fn residual k)))
            (cons 'optimized (eval (lower-demand raw)))
            (cons 'formula oracle))
      n (oracle n))))
(call-with-output-file "out/mini-antt/corpus.tsv"
  (lambda (p)
    (fprintf p "name\tn\tmode\tround\tcount\tcpu_ns\twall_ns\tvalue~%")
    (for-each (lambda (row) (time-case p row)) corpus-cases))
  'replace)
