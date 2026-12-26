(load "mini-antt/compiler.ss")

(define-record-type staged-open
  (fields bindings core type readback residual))

(define (stage-open telescope source)
  (unless (list? telescope)
    (error 'stage-open "expected a list of bindings" telescope))
  (let extend ([entries telescope] [names '()] [types '()] [env '()]
               [bindings '()] [depth 0])
    (if (null? entries)
        (let* ([core (resolve source names)]
               [type (normal (infer core types env) depth)]
               [residual (run (compile-core core))]
               [readback (normal (residual env) depth)])
          (unless (equal? readback (normal (evaluate core env) depth))
            (error 'stage-open "open residual disagrees with direct evaluation" source))
          (make-staged-open (reverse bindings) core type readback residual))
        (let ([entry (car entries)])
          (unless (and (list? entry) (= (length entry) 2)
                       (symbol? (car entry)) (not (eq? (car entry) 'Nat))
                       (not (memq (car entry) names)))
            (error 'stage-open "expected a fresh binding (name type)" entry))
          (let* ([name (car entry)] [annotation (resolve (cadr entry) names)])
            (unless (tag? (infer annotation types env) 'U)
              (error 'stage-open "binding annotation must be a type" entry))
            (extend (cdr entries) (cons name names)
                    (cons (evaluate annotation env) types)
                    (cons (list 'level depth) env)
                    (cons (list name annotation) bindings)
                    (+ depth 1)))))))

(define (instantiate-open staged substitution)
  (let ([bindings (staged-open-bindings staged)])
    (unless (and (list? substitution) (= (length substitution) (length bindings)))
      (error 'instantiate-open "expected one source term per binding" substitution))
    (let extend ([remaining bindings] [terms substitution]
                 [names '()] [types '()] [env '()])
      (if (null? remaining)
          (let* ([core (staged-open-core staged)]
                 [type (normal (evaluate (staged-open-type staged) env) 0)]
                 [direct-type (normal (infer core types env) 0)]
                 [readback (normal ((staged-open-residual staged) env) 0)]
                 [direct (normal (evaluate core env) 0)])
            (unless (and (equal? type direct-type) (equal? readback direct))
              (error 'instantiate-open "instantiation disagrees with direct evaluation"
                     substitution type direct-type readback direct))
            (values type readback))
          (let* ([binding (car remaining)]
                 [expected (evaluate (cadr binding) env)]
                 [term (resolve (car terms) names)]
                 [actual (normal (infer term types env) 0)])
            (unless (equal? actual (normal expected 0))
              (error 'instantiate-open "substitution type mismatch"
                     (car binding) (normal expected 0) actual))
            (extend (cdr remaining) (cdr terms) (cons (car binding) names)
                    (cons expected types) (cons (evaluate term env) env)))))))
