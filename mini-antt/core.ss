(load "lab.ss")
(load "mini-antt/values.ss")

(define evaluator (read-one "mini-antt/evaluator.scm"))

;; Like lab.ss's two-input, except that a binder can extend x. Make that
;; environment explicit on interpreter calls. In the specialized program
;; walk has already descended into the body and x is bound lexically there.
(define (thread-env term)
  (cond [(not (pair? term)) term]
        [(eq? (car term) 'quote) term]
        [(eq? (car term) 'walk) (list 'visit (thread-env (cadr term)) 'x)]
        [else (map thread-env term)]))
(define evaluate
  (eval `(letrec ([visit (lambda (s x) ,(thread-env evaluator))]) visit)))

;; Concrete syntax has names. Binder annotations are outside the binder.
(define (resolve e ctx)
  (define (go x) (resolve x ctx))
  (define (bad) (error 'resolve "invalid Mini-AnTT term" e))
  (define (nat? n) (and (integer? n) (exact? n) (>= n 0)))
  (cond
    [(or (nat? e) (eq? e 'Nat)) e]
    [(symbol? e)
     (let find ([names ctx] [i 0])
       (cond [(null? names) (error 'resolve "unbound variable" e)]
             [(eq? (car names) e) (list 'var i)]
             [else (find (cdr names) (+ i 1))]))]
    [(not (and (list? e) (pair? e))) (bad)]
    [else
     (case (car e)
       [(U) (unless (and (= (length e) 2) (nat? (cadr e))) (bad)) e]
       [(pi lam)
        (unless (and (= (length e) 4) (symbol? (cadr e)) (not (eq? (cadr e) 'Nat)))
          (bad))
        (list (car e) (go (caddr e)) (resolve (cadddr e) (cons (cadr e) ctx)))]
       [else
        (unless (= (length e) (case (car e)
                                [(suc nil head List empty) 2]
                                [(+ * % app Vec push cons) 3]
                                [(fold) 4]
                                [(rec) 5]
                                [else (bad)]))
          (bad))
        (cons (car e) (map go (cdr e)))])]))

;; Semantic types in ctx live in the current open environment. A pi carries
;; its codomain as a function, so instantiation is ordinary application.
(define (infer t ctx env)
  (define depth (length ctx))
  (define (go x) (infer x ctx env))
  (define (value x) (evaluate x env))
  (define (expect-tag ty name)
    (unless (tag? ty name) (error 'infer "expected type constructor" name t))
    ty)
  (define (universe x) (cadr (expect-tag (go x) 'U)))
  (define (check x expected)
    (let ([a (normal (go x) depth)] [b (normal expected depth)])
      (unless (equal? a b) (error 'infer "type mismatch" x a b))))
  (cond
    [(number? t) 'Nat]
    [(eq? t 'Nat) '(U 0)]
    [else
     (case (car t)
       [(U) (list 'U (+ 1 (cadr t)))]
       [(var) (list-ref ctx (cadr t))]
       [(pi lam)
        (let* ([level (universe (cadr t))]
               [domain (value (cadr t))]
               [body-type (infer (caddr t) (cons domain ctx) (cons (list 'level depth) env))])
          (if (eq? (car t) 'pi)
              (list 'U (max level (cadr (expect-tag body-type 'U))))
              (let ([body (normal body-type (+ 1 depth))])
                (list 'pi domain (lambda (v) (evaluate body (cons v env)))))))]
       [(app)
        (let ([f (expect-tag (go (cadr t)) 'pi)])
          (check (caddr t) (cadr f))
          ((caddr f) (value (caddr t))))]
       [(suc) (check (cadr t) 'Nat) 'Nat]
       [(+ * %) (check (cadr t) 'Nat) (check (caddr t) 'Nat) 'Nat]
       [(List) (list 'U (universe (cadr t)))]
       [(empty) (universe (cadr t)) (list 'List (value (cadr t)))]
       [(cons)
        (let ([xs (expect-tag (go (caddr t)) 'List)])
          (check (cadr t) (cadr xs))
          xs)]
       [(fold)
        (let* ([element (cadr (expect-tag (go (cadddr t)) 'List))]
               [result (go (cadr t))])
          (check (caddr t)
                 (list 'pi element
                       (lambda (_) (list 'pi result (lambda (_) result)))))
          result)]
       [(Vec)
        (let ([level (universe (cadr t))])
          (check (caddr t) 'Nat)
          (list 'U level))]
       [(nil) (universe (cadr t)) (list 'Vec (value (cadr t)) 0)]
       [(push)
        (let ([xs (expect-tag (go (caddr t)) 'Vec)])
          (check (cadr t) (cadr xs))
          (list 'Vec (cadr xs) (successor (caddr xs))))]
       [(head)
        (let* ([vec (expect-tag (go (cadr t)) 'Vec)] [n (caddr vec)])
          (unless (or (and (number? n) (> n 0)) (tag? n 'suc))
            (error 'infer "head requires a provably nonempty vector" t))
          (cadr vec))]
       [(rec)
        (let ([m (cadr t)] [base (caddr t)] [step (cadddr t)] [n (car (cddddr t))])
          ;; The motive may return types in any single universe.
          (let ([ty (expect-tag (go m) 'pi)])
            (unless (eq? (cadr ty) 'Nat) (error 'infer "expected Nat motive" t))
            (expect-tag ((caddr ty) (list 'level depth)) 'U))
          (check n 'Nat)
          (let* ([family (value m)] [at (lambda (i) (apply-fn family i))])
            (check base (at 0))
            (check step (list 'pi 'Nat
                              (lambda (i)
                                (list 'pi (at i) (lambda (_) (at (successor i)))))))
            (at (value n))))]
       [else (error 'infer "unknown core term" t)])]))

(define (elaborate e)
  (let* ([t (resolve e '())] [type (infer t '() '())])
    (values t (normal type 0))))
(define (normalize e)
  (let-values ([(t type) (elaborate e)])
    (normal (evaluate t '()) 0)))

;; The two optional rewrites work on checked, nameless syntax. A binder
;; scopes over the body only. Depth counts intervening binders, which also
;; matter when a term appears in an annotation or a dependent index.
(define (map-core-children term depth visit)
  (cond [(not (pair? term)) term]
        [(memq (car term) '(var U)) term]
        [(memq (car term) '(lam pi))
         (list (car term) (visit (cadr term) depth)
               (visit (caddr term) (+ depth 1)))]
        [else (cons (car term) (map (lambda (x) (visit x depth)) (cdr term)))]))

;; A rewrite may preserve values but invalidate a definitional equality.
;; Refuse a changed type, and surface unexpected errors in the pass.
(define (preserves-core-type? candidate type)
  (guard (condition [(and (who-condition? condition)
                          (eq? (condition-who condition) 'infer)) #f])
    (equal? (normal (infer candidate '() '()) 0) type)))
