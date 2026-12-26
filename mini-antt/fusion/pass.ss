;; Load after mini-antt/compiler.ss.
(define (fuse-fold-map source)
  (define (form? term name)
    (and (pair? term) (eq? (car term) name)))

  ;; Apply a transformation to the immediate children, entering a binder
  ;; only for its body.
  (define (under term depth visit)
    (cond [(not (pair? term)) term]
          [(memq (car term) '(var U)) term]
          [(memq (car term) '(lam pi))
           (list (car term) (visit (cadr term) depth)
                 (visit (caddr term) (+ depth 1)))]
          [else (cons (car term) (map (lambda (x) (visit x depth)) (cdr term)))]))

  ;; Inspect annotations and bodies as well as ordinary operands.
  (define (independent? term depth)
    (let ([independent #t])
      (let visit ([term term] [depth depth])
        (if (form? term 'var)
            (when (= (cadr term) depth) (set! independent #f))
            (under term depth visit))
        term)
      independent))

  (define (lift-two term)
    (let visit ([term term] [depth 0])
      (if (and (form? term 'var) (>= (cadr term) depth))
          (list 'var (+ 2 (cadr term)))
          (under term depth visit))))

  (define (fuse term)
    (and (form? term 'fold)
         (form? (cadddr term) 'fold)
         (let* ([inner (cadddr term)] [step (caddr inner)])
           (and (equal? (cadr inner) '(empty Nat))
                (form? step 'lam)
                (equal? (cadr step) 'Nat)
                (form? (caddr step) 'lam)
                (equal? (cadr (caddr step)) '(List Nat))
                (let ([body (caddr (caddr step))]
                      [combine (caddr term)])
                  (and (form? body 'cons)
                       (equal? (caddr body) '(var 0))
                       (form? (cadr body) 'app)
                       (equal? (caddr (cadr body)) '(var 1))
                       (independent? (cadr body) 0)
                       (form? combine 'lam)
                       (equal? (cadr combine) 'Nat)
                       (form? (caddr combine) 'lam)
                       (equal? (cadr (caddr combine)) 'Nat)
                       ;; The new accumulator occupies the old tail's slot.
                       ;; The mapped head cannot reference that slot.
                       `(fold ,(cadr term)
                              (lam Nat (lam Nat
                                (app (app ,(lift-two combine) ,(cadr body))
                                     (var 0))))
                              ,(cadddr inner))))))))

  (define (rewrite term depth)
    (let ([descended (under term depth rewrite)])
      (or (fuse descended) descended)))

  (let-values ([(original type) (elaborate source)])
    (let ([candidate (rewrite original 0)])
      ;; A rewrite inside a dependent term can invalidate definitional
      ;; equality even when the fold computes the same result.
      (guard (condition [(and (who-condition? condition)
                              (eq? (condition-who condition) 'infer))
                         original])
        (if (equal? (normal (infer candidate '() '()) 0) type)
            candidate
            original)))))
