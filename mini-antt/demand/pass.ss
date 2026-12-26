;; Load after mini-antt/compiler.ss.
(define (project-vector-heads source)
  (define decisions '())
  (define (form? term name)
    (and (pair? term) (eq? (car term) name)))

  (define (under term depth visit)
    (cond [(not (pair? term)) term]
          [(memq (car term) '(var U)) term]
          [(memq (car term) '(lam pi))
           (list (car term) (visit (cadr term) depth)
                 (visit (caddr term) (+ depth 1)))]
          [else (cons (car term) (map (lambda (x) (visit x depth)) (cdr term)))]))

  ;; Remove the accumulator binder, shifting all outer references.
  ;; The binder's slot changes under lambdas and dependent function types.
  (define (without-accumulator field)
    (call/cc
     (lambda (refuse)
       (let visit ([term field] [depth 0])
         (if (form? term 'var)
             (let ([index (cadr term)])
               (cond [(= index depth) (refuse #f)]
                     [(> index depth) (list 'var (- index 1))]
                     [else term]))
             (under term depth visit))))))

  (define (positive-literal? n)
    (and (integer? n) (exact? n) (> n 0)))

  (define (predecessor bound)
    (cond [(positive-literal? bound) (- bound 1)]
          [(form? bound 'suc) (cadr bound)]
          [(form? bound '+)
           (let ([left (cadr bound)] [right (caddr bound)])
             (cond [(positive-literal? right) (list '+ left (- right 1))]
                   [(positive-literal? left) (list '+ (- left 1) right)]
                   [else #f]))]
          [else #f]))

  (define (refuse reason term)
    (set! decisions (cons reason decisions))
    term)

  (define (project term)
    (let ([fold (cadr term)])
      (if (not (form? fold 'rec))
          (refuse 'head-without-rec term)
          (let* ([step (cadddr fold)]
                 [index (predecessor (car (cddddr fold)))])
            (cond
              [(not index) (refuse 'unproved-positive-bound term)]
              [(not (and (form? step 'lam)
                         (form? (caddr step) 'lam)
                         (form? (caddr (caddr step)) 'push)))
               (refuse 'step-without-direct-push term)]
              [else
               (let ([field (without-accumulator (cadr (caddr (caddr step))))])
                 (if field
                     (begin
                       (set! decisions (cons 'projected decisions))
                       `(app (lam Nat ,field) ,index))
                     (refuse 'accumulator-dependency term)))])))))

  (define (rewrite term depth)
    (let ([descended (under term depth rewrite)])
      (if (form? descended 'head) (project descended) descended)))

  (let-values ([(original type) (elaborate source)])
    (let ([candidate (rewrite original 0)])
      (guard (condition [(and (who-condition? condition)
                              (eq? (condition-who condition) 'infer))
                         (values original '(type-recheck-failed))])
        (if (equal? (normal (infer candidate '() '()) 0) type)
            (values candidate (reverse decisions))
            (values original '(type-recheck-failed)))))))

(define (compile-nat-projected source)
  (checked-unary source)
  (let-values ([(term decisions) (project-vector-heads source)])
    (values (lower (compile-core term)) decisions)))
