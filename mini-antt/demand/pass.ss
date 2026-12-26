;; Load after mini-antt/compiler.ss.
(define (project-vector-heads source)
  (define decisions '())

  ;; Remove the accumulator binder, shifting all outer references.
  ;; The binder's slot changes under lambdas and dependent function types.
  (define (without-accumulator field)
    (call/cc
     (lambda (refuse)
       (let visit ([term field] [depth 0])
         (if (tag? term 'var)
             (let ([index (cadr term)])
               (cond [(= index depth) (refuse #f)]
                     [(> index depth) (list 'var (- index 1))]
                     [else term]))
             (map-core-children term depth visit))))))

  (define (positive-literal? n)
    (and (integer? n) (exact? n) (> n 0)))

  (define (predecessor bound)
    (cond [(positive-literal? bound) (- bound 1)]
          [(tag? bound 'suc) (cadr bound)]
          [(tag? bound '+)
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
      (if (not (tag? fold 'rec))
          (refuse 'head-without-rec term)
          (let* ([step (cadddr fold)]
                 [index (predecessor (car (cddddr fold)))])
            (cond
              [(not index) (refuse 'unproved-positive-bound term)]
              [(not (and (tag? step 'lam)
                         (tag? (caddr step) 'lam)
                         (tag? (caddr (caddr step)) 'push)))
               (refuse 'step-without-direct-push term)]
              [else
               (let ([field (without-accumulator (cadr (caddr (caddr step))))])
                 (if field
                     (begin
                       (set! decisions (cons 'projected decisions))
                       `(app (lam Nat ,field) ,index))
                     (refuse 'accumulator-dependency term)))])))))

  (define (rewrite term depth)
    (let ([descended (map-core-children term depth rewrite)])
      (if (tag? descended 'head) (project descended) descended)))

  (let-values ([(original type) (elaborate source)])
    (let ([candidate (rewrite original 0)])
      (if (preserves-core-type? candidate type)
          (values candidate (reverse decisions))
          (values original '(type-recheck-failed))))))

(define (compile-nat-projected source)
  (checked-unary source)
  (let-values ([(term decisions) (project-vector-heads source)])
    (values (lower (compile-core term)) decisions)))
