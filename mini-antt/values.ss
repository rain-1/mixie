;; The semantic domain. Functions capture the environment at introduction.
;; Open computations stay neutral until readback. Their syntax is never eval'd.
(define-syntax make-fn
  (syntax-rules ()
    [(_ env domain body)
     (list 'lam domain (lambda (a) (let ([env (cons a env)]) body)))]))
(define-syntax make-pi
  (syntax-rules ()
    [(_ env domain body)
     (list 'pi domain (lambda (a) (let ([env (cons a env)]) body)))]))

(define (tag? x t) (and (pair? x) (eq? (car x) t)))
(define (apply-fn f a)
  (if (tag? f 'lam) ((caddr f) a) (list 'app f a)))
(define (successor n) (if (number? n) (+ 1 n) (list 'suc n)))
(define (nat-op op m n)
  (if (and (number? m) (number? n))
      (case op [(+) (+ m n)] [(*) (* m n)] [(%) (if (= n 0) m (modulo m n))])
      (list op m n)))
(define (nat-elim motive base step n)
  (cond
    [(number? n)
     (let next ([i 0] [a base])
       (if (= i n) a (next (+ i 1) (apply-fn (apply-fn step i) a))))]
    [(tag? n 'suc)
     (let ([k (cadr n)])
       (apply-fn (apply-fn step k) (nat-elim motive base step k)))]
    [else (list 'rec motive base step n)]))
(define (vector-head v)
  (if (tag? v 'push) (cadr v) (list 'head v)))
(define (list-fold base step xs)
  (cond
    [(tag? xs 'empty) base]
    [(tag? xs 'cons)
     (apply-fn (apply-fn step (cadr xs)) (list-fold base step (caddr xs)))]
    [else (list 'fold base step xs)]))

;; Reify a value using de Bruijn levels for fresh variables and indices
;; for output. No host expression or generated symbol enters the result.
(define (normal v depth)
  (define (go t) (normal t depth))
  (cond
    [(not (pair? v)) v]
    [(eq? (car v) 'level) (list 'var (- depth (cadr v) 1))]
    [(memq (car v) '(pi lam))
     (list (car v) (go (cadr v))
           (normal ((caddr v) (list 'level depth)) (+ 1 depth)))]
    [else (cons (car v) (map go (cdr v)))]))
