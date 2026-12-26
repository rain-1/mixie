;; Input is the output of the Mixie-generated compiler on a checked
;; Nat -> Nat term. A direct, separate backend removes the semantic domain.
;; No input is supplied to this pass. It never sees the original term.
(define (lower residual) (lower-mode residual #f))
(define (lower-demand residual) (lower-mode residual #t))
(define (lower-mode residual shortcut?)
  (define (bad r) (error 'lower "unrecognized residual" r))
  (define (literal r)
    (if (and (list? r) (= (length r) 2) (eq? (car r) 'quote))
        (cadr r)
        (bad r)))
  ;; Head of a successor-length fold can skip the prefix when the final
  ;; step constructs a pair and its first field never reads the accumulator.
  ;; The syntax is the pure, total, checked fragment only. Every lexical
  ;; depth has a different name. Even a nested occurrence blocks the rewrite.
  (define (mentions? x e)
    (if (pair? e) (or (mentions? x (car e)) (mentions? x (cdr e))) (eq? x e)))
  (define (form? expr op)
    (and (pair? expr) (eq? (car expr) op)))
  (define (project fold env)
    (and (form? fold 'nat-elim)
         (form? (car (cddddr fold)) 'successor)
         (let ([step (go (cadddr fold) env)])
           (and (form? step 'lambda)
                (form? (caddr step) 'lambda)
                (let* ([inner (caddr step)] [result (caddr inner)])
                  (and (form? result 'cons)
                       (not (mentions? (caadr inner) (cadr result)))
                       `(let ([,(caadr step) ,(go (cadar (cddddr fold)) env)])
                          ,(cadr result))))))))
  (define (go r env)
    (define (sub e) (go e env))
    (define (arity n)
      (unless (= (length (cdr r)) n) (bad r)))
    (unless (and (list? r) (pair? r)) (bad r))
    (case (car r)
      [(quote)
       (let ([v (literal r)])
         (cond [(number? v) v]
               [(or (eq? v 'Nat) (and (pair? v) (eq? (car v) 'U))) #f]
               [else (bad r)]))]
      [(list-ref)
       (arity 2)
       (unless (eq? (cadr r) 'x) (bad r))
       (list-ref env (literal (caddr r)))]
      [(make-fn)
       (arity 3)
       (unless (eq? (cadr r) 'x) (bad r))
       (let ([v (string->symbol (format "v~d" (length env)))])
         `(lambda (,v) ,(go (cadddr r) (cons v env))))]
      [(make-pi) #f]
      [(apply-fn) (arity 2) (map sub (cdr r))]
      [(successor) (arity 1) `(+ ,(sub (cadr r)) 1)]
      [(nat-op)
       (arity 3)
       (let ([op (literal (cadr r))] [a (sub (caddr r))] [b (sub (cadddr r))])
         (case op
           [(+ *) (list op a b)]
           [(%) (if (and (number? b) (> b 0))
                    `(modulo ,a ,b)
                    `(let ([m ,a] [n ,b]) (if (zero? n) m (modulo m n))))]
           [else (bad r)]))]
      [(list)
       (case (literal (cadr r))
         [(Vec List) #f]
         [(nil empty) (arity 2) ''()]
         [(push cons) (arity 3) `(cons ,@(map sub (cddr r)))]
         [else (bad r)])]
      [(list-fold)
       (arity 3)
       (let ([base (sub (cadr r))] [step (sub (caddr r))] [xs (sub (cadddr r))])
         `(let ([initial ,base] [step ,step] [items ,xs])
            (let next ([tail items])
              (if (null? tail) initial ((step (car tail)) (next (cdr tail)))))))]
      [(vector-head)
       (arity 1)
       (or (and shortcut? (project (cadr r) env)) `(car ,(sub (cadr r))))]
      [(nat-elim)
       (arity 4)
       ;; Evaluate the bound, base and step once. Only v0, v1, ... are
       ;; free in subterms, so the loop variables cannot capture any.
       (let ([base (sub (caddr r))] [step (sub (cadddr r))]
             [n (sub (car (cddddr r)))])
         `(let ([limit ,n] [initial ,base] [step ,step])
            (let next ([i 0] [a initial])
              (if (= i limit) a (next (+ i 1) ((step i) a))))))]
      [else (bad r)]))
  (go residual '()))
