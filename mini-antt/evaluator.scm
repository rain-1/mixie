;; s is a checked core term. x is its lexical environment.
;; Binder bodies run with an extended x. The natural being eliminated
;; stays dynamic even when the syntax of the step is completely known.
(cond
  [(number? s) (lift s)]
  [(eq? s 'Nat) (lift 'Nat)]
  [(eq? (car s) 'U) (lift s)]
  [(eq? (car s) 'var) (later list-ref x (lift (cadr s)))]
  [(eq? (car s) 'pi) (later make-pi x (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) 'lam) (later make-fn x (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) 'app) (later apply-fn (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) 'suc) (later successor (walk (cadr s)))]
  [(eq? (car s) '+) (later nat-op (lift '+) (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) '*) (later nat-op (lift '*) (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) '%) (later nat-op (lift '%) (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) 'rec)
   (later nat-elim (walk (cadr s)) (walk (caddr s))
                   (walk (cadr (cddr s))) (walk (caddr (cddr s))))]
  [(eq? (car s) 'Vec) (later list (lift 'Vec) (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) 'nil) (later list (lift 'nil) (walk (cadr s)))]
  [(eq? (car s) 'push) (later list (lift 'push) (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) 'head) (later vector-head (walk (cadr s)))]
  [(eq? (car s) 'List) (later list (lift 'List) (walk (cadr s)))]
  [(eq? (car s) 'empty) (later list (lift 'empty) (walk (cadr s)))]
  [(eq? (car s) 'cons) (later list (lift 'cons) (walk (cadr s)) (walk (caddr s)))]
  [(eq? (car s) 'fold)
   (later list-fold (walk (cadr s)) (walk (caddr s)) (walk (cadr (cddr s))))]
  [else (later error (lift 'mini) (lift '"unknown term") (lift s))])
