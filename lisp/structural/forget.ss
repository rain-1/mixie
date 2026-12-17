;; This is a genuine use of the third projection in discovery. Only
;; trusted interpreter text goes through host compilation. The generated
;; compiler consumes validated order expressions as ordinary data.
(define order-language (read-one "lisp/structural/order.scm"))
(define order-generator (delay (mix mix-source mix-source)))
(define order-compiler (delay ((run (force order-generator)) order-language)))
(define order-compile (delay (run (force order-compiler))))
(define (order-expression? t)
  (or (boolean? t)
      (and (pair? t)
           (case (car t)
             [(< =) (and (= (length t) 3) (for-all (lambda (x) (memq x '(wanted value))) (cdr t)))]
             [(if) (and (= (length t) 4) (for-all order-expression? (cdr t)))]
             [else #f]))))
(define (order-body expr)
  (unless (order-expression? expr) (rec-reject "expected a pure order test" expr))
  ((force order-compile) expr))
(define (order-table code)
  (map (lambda (v) (guest-result (guest-call (unary-program code) (cons 1 v)))) '(0 1 2)))
(define (forget-counterexample table)
  ;; Every weak order on (future query, nearer, farther) has a
  ;; representative in this cube. The test sees only <, = and branches.
  (define (hit? q x) (list-ref table (cond [(< x q) 0] [(= q x) 1] [else 2])))
  (define (any f) (exists f '(0 1 2)))
  (any (lambda (q)
         (any (lambda (near)
                (any (lambda (far)
                       (and (not (hit? near far)) (hit? q far) (not (hit? q near))
                            (list q near far)))))))))
(define (discover-frontier source)
  (define defs (struct-definitions source 1))
  (unless (and (= (length defs) 2) (memv (length (cadar defs)) '(2 3)))
    (rec-reject "expected a first-hit helper and a fold" source))
  (let* ([d (car defs)] [main (cadr defs)] [xs (caadr main)] [body (caddr main)]
         [distance? (= (length (cadr d)) 3)])
    (define (unfold live?)
      (define (project op v)
        (unless (equal? v '#(items)) (rec-reject "expected a list" v))
        (case op
          [(null?) (not live?)] [(pair?) live?]
          [else
           (unless live? (rec-reject "unguarded search" op))
           (case op [(car) 'value] [(cdr) '#(tail)] [else (rec-reject "bad projection" op)])]))
      (define (invoke fn args)
        (unless (and (equal? (list-head args 2) '(#(tail) wanted))
                     (or (not distance?) (member (caddr args) '((+ dist 1) (+ 1 dist)))))
          (rec-reject "search must preserve the key and advance one position" args))
        '(read next))
      (struct-unfold defs d (if distance? '(#(items) wanted dist) '(#(items) wanted)) project invoke))
    (define empty (unfold #f))
    (define live-step (unfold #t))
    (define step
      (cond [(equal? live-step '(read next)) '(if #f 0 (read next))]
            [(not (index-occurs? 'read live-step)) (list 'if #t live-step '(read next))]
            [else live-step]))
    (define query (append (list (car d) (list 'cdr xs) (list 'car xs)) (if distance? '(1) '())))
    (define recur (list (car main) (list 'cdr xs)))
    (define (fold? expr)
      (and (pair? expr)
           (case (car expr)
             [(cons) (equal? (cdr expr) (list query recur))]
             [(+ max min) (or (equal? (cdr expr) (list query recur))
                              (equal? (cdr expr) (list recur query)))]
             [else #f])))
    (unless (and (pair? body) (= (length body) 4) (eq? (car body) 'if)
                 (equal? (cadr body) (list 'null? xs)) (fold? (cadddr body))
                 (if (eq? 'cons (car (cadddr body))) (eq? (caddr body) xs) (exact-real? (caddr body)))
                 (pair? step) (eq? (car step) 'if) (equal? (cadddr step) '(read next))
                 (not (index-occurs? 'read (caddr step))) (exact-real? empty))
      (rec-reject "not a first-hit suffix fold" source))
    (let* ([code (order-body (cadr step))] [table (order-table code)]
           [witness (forget-counterexample table)] [op (car (cadddr body))])
      (when witness (rec-reject "later candidate may still be needed" witness))
      (vector 'frontier defs code table empty (caddr step) op (if (eq? op 'cons) ''() (caddr body))))))

;; State = (answer . (suffix-length . candidates)). Each candidate
;; stores its value and suffix length, so its distance survives popping.
(define (frontier-program p)
  ;; Substitute for the two matched calls in source order, including on signed-zero ties.
  (define main (cadr (vector-ref p 1)))
  (define combine (cadddr (caddr main)))
  (define (operand call)
    (if (eq? (car call) (car main)) '(car s) 'result))
  `(let ((accept (lambda (x) ,(vector-ref p 2))))
     (lambda (input)
       (car
         ((rec fold (xs)
            (if (null? xs) (cons ,(vector-ref p 7) (cons 0 '()))
                (let ((s (fold (cdr xs))) (wanted (car xs)) (rank (+ 1 (car (cdr s))))
                      (live ((rec trim (stack)
                               (if (null? stack) stack
                                   (if (accept (cons wanted (car (car stack)))) stack
                                       (trim (cdr stack)))))
                             (cdr (cdr s))))
                      (result (if (null? live) ,(vector-ref p 4)
                                  (let ((value (car (car live))) (dist (- rank (cdr (car live)))))
                                    ,(vector-ref p 5)))))
                  (cons (,(vector-ref p 6) ,@(map operand (cdr combine)))
                        (cons rank (cons (cons wanted rank) live)))))) input)))))
