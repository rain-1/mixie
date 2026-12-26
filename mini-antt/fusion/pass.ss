;; Load after mini-antt/compiler.ss.
(define (fuse-fold-map source)

  ;; Inspect annotations and bodies as well as ordinary operands.
  (define (independent? term depth)
    (let ([independent #t])
      (let visit ([term term] [depth depth])
        (if (tag? term 'var)
            (when (= (cadr term) depth) (set! independent #f))
            (map-core-children term depth visit))
        term)
      independent))

  (define (lift-two term)
    (let visit ([term term] [depth 0])
      (if (and (tag? term 'var) (>= (cadr term) depth))
          (list 'var (+ 2 (cadr term)))
          (map-core-children term depth visit))))

  (define (fuse term)
    (and (tag? term 'fold)
         (tag? (cadddr term) 'fold)
         (let* ([inner (cadddr term)] [step (caddr inner)])
           (and (equal? (cadr inner) '(empty Nat))
                (tag? step 'lam)
                (equal? (cadr step) 'Nat)
                (tag? (caddr step) 'lam)
                (equal? (cadr (caddr step)) '(List Nat))
                (let ([body (caddr (caddr step))]
                      [combine (caddr term)])
                  (and (tag? body 'cons)
                       (equal? (caddr body) '(var 0))
                       (tag? (cadr body) 'app)
                       (equal? (caddr (cadr body)) '(var 1))
                       (independent? (cadr body) 0)
                       (tag? combine 'lam)
                       (equal? (cadr combine) 'Nat)
                       (tag? (caddr combine) 'lam)
                       (equal? (cadr (caddr combine)) 'Nat)
                       ;; The new accumulator occupies the old tail's slot.
                       ;; The mapped head cannot reference that slot.
                       `(fold ,(cadr term)
                              (lam Nat (lam Nat
                                (app (app ,(lift-two combine) ,(cadr body))
                                     (var 0))))
                              ,(cadddr inner))))))))

  (define (rewrite term depth)
    (let ([descended (map-core-children term depth rewrite)])
      (or (fuse descended) descended)))

  (let-values ([(original type) (elaborate source)])
    (let ([candidate (rewrite original 0)])
      (if (preserves-core-type? candidate type) candidate original))))
