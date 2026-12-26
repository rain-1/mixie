;; Timed calls use an already checked term or an already built function.
;; No input is known when generating code. Each batch checks its result.
(load "mini-antt/compiler.ss")
(define (ns kind)
  (let ([t (current-time kind)]) (+ (* 1000000000 (time-second t)) (time-nanosecond t))))
(define (cpu) (ns 'time-process))
(define (wall) (ns 'time-monotonic))

(define (batch f n expected count)
  (let* ([start (cpu)] [elapsed (wall)]
         [sum (let again ([i count] [total 0])
                (if (zero? i) total (again (- i 1) (+ total (f n)))))]
         [duration (- (wall) elapsed)] [cost (- (cpu) start)])
    (assert (= sum (* count expected)))
    (list cost duration)))

;; Aim for at least 8ms CPU per sample. Keep the same batch size for
;; a configuration through all rotations, including GC inside the batch.
(define (calibrate f n expected)
  (let grow ([k 1])
    (let ([dt (car (batch f n expected k))])
      (if (or (>= dt 8000000) (>= k 2097152)) k
          (grow (* 2 k))))))

(define (rotate xs) (append (cdr xs) (list (car xs))))
(define (measure-row p name funcs n expected)
  (let ([jobs (map (lambda (item)
                     (list (car item) (cdr item) (calibrate (cdr item) n expected)))
                   funcs)])
    (do ([i 0 (+ 1 i)] [order jobs (rotate order)]) [(= i 12)]
      (for-each
       (lambda (job)
         (let* ([mode (car job)] [count (caddr job)]
                [sample (batch (cadr job) n expected count)])
           (fprintf p "~a\t~d\t~a\t~d\t~d\t~d\t~d\t~d~%"
                    name n mode i count (car sample) (cadr sample) expected)))
       order))))

(define (time-build p name t)
  (do ([i 0 (+ i 1)]) [(= i 9)]
    (let* ([start (cpu)] [raw (compile-core t)] [mid (cpu)]
           [code (lower raw)] [ready (cpu)]
           [f (eval code)] [end (cpu)])
      (assert (= (f 10) (apply-fn (evaluate t '()) 10)))
      (fprintf p "~a\t~d\t~d\t~d\t~d~%" name i (- mid start) (- ready mid) (- end ready)))))

(define cases (read-one "out/mini-antt/cases.scm"))
(call-with-output-file "out/mini-antt/build.tsv"
  (lambda (p)
    (fprintf p "name\tround\tmix_ns\tlower_ns\tchez_ns~%")
    (for-each (lambda (c) (time-build p (car c) (cadr c))) cases))
  'replace)
(call-with-output-file "out/mini-antt/scheme.tsv"
  (lambda (p)
    (fprintf p "name\tn\tmode\tround\tcount\tcpu_ns\twall_ns\tvalue~%")
    (for-each
     (lambda (c)
       (let* ([name (car c)] [t (cadr c)] [raw (compile-core t)]
              [interpreted (evaluate t '())] [residual ((run raw) '())]
              [primary (list (cons 'interp (lambda (n) (apply-fn interpreted n)))
                           (cons 'mix (lambda (n) (apply-fn residual n)))
                           (cons 'lowered (eval (lower raw))))]
              [funcs (if (eq? name 'indexed)
                         (cons (cons 'project (eval (lower-demand raw))) primary)
                         primary)])
         (for-each
          (lambda (n)
            (measure-row p name funcs n (cadr (assv n (caddr c)))))
          '(64 1024 4096))
         (printf "PASS timed ~a~%" name)
         (flush-output-port)))
     cases))
  'replace)
