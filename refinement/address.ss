;; Experimental postpass for the refinement compiler. Run after rf-source.
;; A state records equalities among formals, integral formals and an
;; integral return. Begin with all assertions and weaken them at every
;; incoming edge, including calls whose result is never cached.
(define (addr-facts eqs)
  (define (start d)
    (let ([fields (iota (length (cadr d)))])
      (vector (make-list (length fields) 0) fields #t)))
  (define (round old)
    (define next (map vector-copy old))
    (define (walk d)
      (define f (car d))
      (define state (list-ref old f))
      ;; Use integer IDs for symbolic terms to avoid duplicating let-bound trees.
      (define terms (make-hashtable equal-hash equal?))
      (define (term value integral)
        (unless (hashtable-contains? terms value)
          (hashtable-set! terms value (hashtable-size terms)))
        (cons (hashtable-ref terms value #f) integral))
      (define (visit t env)
        (define (sub x) (visit x env))
        (cond
          [(eq? t 'size) (term t #t)]
          [(symbol? t) (cdr (assq t env))]
          [(not (pair? t)) (term t (and (integer? t) (exact? t)))]
          [(eq? (car t) 'bind)
           (visit (cadddr t) (cons (cons (cadr t) (sub (caddr t))) env))]
          [(eq? (car t) 'call)
           (let* ([g (caddr t)] [target (list-ref next g)] [args (map sub (cadddr t))]
                  [ids (map car args)] [positions (iota (length args))]
                  [classes (vector-ref target 0)])
             ;; Split existing classes by the actual expressions on this edge.
             (vector-set! target 0
               (map (lambda (k v)
                      (find (lambda (i) (and (= k (list-ref classes i))
                                             (= v (list-ref ids i)))) positions))
                    classes ids))
             (vector-set! target 1
               (filter (lambda (i) (cdr (list-ref args i))) (vector-ref target 1)))
             (term (list 'call g ids) (vector-ref (list-ref old g) 2)))]
          [else
           (let ([args (map sub (if (eq? (car t) 'array-ref) (cddr t) (cdr t)))])
             (term (cons (car t) (map car args))
                   (case (car t)
                     [(if) (and (cdr (cadr args)) (cdr (caddr args)))]
                     [(+ - * min max) (for-all cdr args)]
                     [(bits-and bits-or) #t]
                     [else #f])))]))
      (let* ([env (map (lambda (x rep i)
                         (cons x (term (list 'field rep)
                                       (and (memv i (vector-ref state 1)) #t))))
                       (cadr d) (vector-ref state 0) (iota (length (cadr d))))]
             [result (visit (caddr d) env)])
        (unless (cdr result) (vector-set! (list-ref next f) 2 #f))))
    (for-each walk eqs)
    next)
  ;; The only external edge has one argument, the integer cursor 0.
  (assert (= 1 (length (cadr (car (last-pair eqs))))))
  (let loop ([facts (map start eqs)])
    (let ([new (round facts)]) (if (equal? facts new) facts (loop new)))))

;; If all keys have integral coordinates, id + salt * index identifies
;; the procedure by its residue. Rationals from input data can violate
;; this, so retain every tag unless the check succeeds or there's one job.
(define (addr-project jobs facts)
  (define (state job) (list-ref facts (rf-field job 'function)))
  (define tag?
    (and (> (length jobs) 1)
         (not (for-all
                (lambda (j)
                  (for-all (lambda (i) (memv i (vector-ref (state j) 1)))
                           (rf-field j 'key))) jobs))))
  (map
    (lambda (j)
      (let* ([classes (vector-ref (state j) 0)]
             [key (rf-field j 'key)]
             [guard (rf-field j 'guard)]
             [pivot (and (pair? key) (list-ref classes (car key)))])
        (assert (for-all (lambda (i) (memv i guard)) key))
        ;; Drop one class appearing in the key. Its coefficient in the
        ;; linear address is strictly positive even if it appears twice.
        (let loop ([rest guard] [seen (if pivot (list pivot) '())] [kept '()])
          (if (null? rest)
              (list (rf-field j 'function) tag? (reverse kept))
              (let ([k (list-ref classes (car rest))])
                (loop (cdr rest) (cons k seen)
                      (if (memv k seen) kept (cons (car rest) kept))))))))
    jobs))

;; Replace just the cache-access expression. Keep the emitted body, call
;; sites, address arithmetic and table threading exactly as in rf-code.
(define (addr-code eqs jobs projections)
  (define seen '())
  (define (access address fields)
    (define (hit xs cell)
      (if (null? xs) #t
          `(if (= ,(car xs) (car ,cell)) ,(hit (cdr xs) (list 'cdr cell)) #f)))
    (define payload (fold-right (lambda (x r) (list 'cons x r)) '(car out) fields))
    (define miss
      `(let ((out (compute 0)))
         (cons (car out) (hash-put (cdr out) key ,payload))))
    ;; Empty list is disjoint from all scalar results and nonempty records.
    `(let ((key ,address) (saved (hash-get memo key (quote ()))))
       ,(if (null? fields) `(if (null? saved) ,miss (cons saved memo))
            `(if (if (null? saved) #f ,(hit fields 'saved))
                 (cons ,(fold-left (lambda (e x) (list 'cdr e)) 'saved fields) memo)
                 ,miss))))
  (define (rewrite e)
    (if (and (pair? e) (eq? (car e) 'let)
             (pair? (cadr e)) (eq? (caaadr e) 'key))
        (let* ([address (cadr (caadr e))] [id (cadr address)]
               [plan (assv id projections)] [vars (cadr (list-ref eqs id))]
               [fields (rf-pick vars (caddr plan))])
          (assert (equal? (cadr e) `((key ,address) (saved (hash-get memo key #f)))))
          (assert (not (memv id seen)))
          (set! seen (cons id seen))
          (access address (if (cadr plan) (cons id fields) fields)))
        (if (pair? e) (map rewrite e) e)))
  (if (for-all cadr projections)
      (rf-code eqs
        (map (lambda (j proj)
               (assert (= (rf-field j 'function) (car proj)))
               (cons (list 'guard (caddr proj)) (remq (assq 'guard j) j))) jobs projections))
      (let ([code (rewrite (rf-code eqs jobs))])
        (assert (= (length seen) (length jobs)))
        (assert (null? (free (core code))))
        code)))
