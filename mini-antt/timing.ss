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
